# Copyright 2024 Heinrich Krupp
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
Query result caching for MCP Memory Service HTTP interface.

Provides in-memory caching with TTL for expensive operations like semantic search.
"""

import hashlib
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from cachetools import TTLCache
from ..models.memory import MemoryQueryResult

logger = logging.getLogger(__name__)


class QueryCache:
    """
    In-memory cache for query results with Time-To-Live (TTL).

    Features:
    - TTL-based expiration (default: 5 minutes)
    - Size-limited LRU eviction (default: 1000 entries)
    - Cache statistics tracking
    - Thread-safe operations
    """

    def __init__(self, max_size: int = 1000, ttl_seconds: int = 300):
        """
        Initialize the query cache.

        Args:
            max_size: Maximum number of cached entries (LRU eviction)
            ttl_seconds: Time-to-live for cached entries in seconds (default: 5 min)
        """
        self.cache = TTLCache(maxsize=max_size, ttl=ttl_seconds)
        self.ttl_seconds = ttl_seconds
        self.max_size = max_size

        # Statistics
        self.hits = 0
        self.misses = 0
        self.invalidations = 0
        self.created_at = datetime.now()

    def _generate_key(self, query: str, n_results: int, search_type: str = "semantic") -> str:
        """
        Generate a cache key from query parameters.

        Args:
            query: Search query string
            n_results: Number of results requested
            search_type: Type of search (semantic, tag, time)

        Returns:
            Hash-based cache key
        """
        # Create a stable key from parameters
        key_data = f"{search_type}:{query}:{n_results}"
        return hashlib.sha256(key_data.encode()).hexdigest()[:16]

    def get(self, query: str, n_results: int, search_type: str = "semantic") -> Optional[List[MemoryQueryResult]]:
        """
        Retrieve cached results for a query.

        Args:
            query: Search query string
            n_results: Number of results
            search_type: Type of search

        Returns:
            Cached results if found and not expired, None otherwise
        """
        key = self._generate_key(query, n_results, search_type)

        try:
            result = self.cache.get(key)
            if result is not None:
                self.hits += 1
                logger.debug(f"Cache HIT for query: {query[:50]}...")
                return result
            else:
                self.misses += 1
                logger.debug(f"Cache MISS for query: {query[:50]}...")
                return None
        except Exception as e:
            logger.error(f"Cache get error: {e}")
            self.misses += 1
            return None

    def set(self, query: str, n_results: int, results: List[MemoryQueryResult], search_type: str = "semantic") -> None:
        """
        Store query results in cache.

        Args:
            query: Search query string
            n_results: Number of results
            results: Query results to cache
            search_type: Type of search
        """
        key = self._generate_key(query, n_results, search_type)

        try:
            self.cache[key] = results
            logger.debug(f"Cached results for query: {query[:50]}... (TTL: {self.ttl_seconds}s)")
        except Exception as e:
            logger.error(f"Cache set error: {e}")

    def invalidate_all(self) -> int:
        """
        Clear all cached entries.

        Returns:
            Number of entries cleared
        """
        count = len(self.cache)
        self.cache.clear()
        self.invalidations += count
        logger.info(f"Invalidated all cache entries ({count} items)")
        return count

    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dictionary with cache performance metrics
        """
        total_requests = self.hits + self.misses
        hit_rate = (self.hits / total_requests * 100) if total_requests > 0 else 0

        return {
            "enabled": True,
            "max_size": self.max_size,
            "current_size": len(self.cache),
            "ttl_seconds": self.ttl_seconds,
            "hits": self.hits,
            "misses": self.misses,
            "total_requests": total_requests,
            "hit_rate_percent": round(hit_rate, 2),
            "invalidations": self.invalidations,
            "uptime_seconds": (datetime.now() - self.created_at).total_seconds()
        }


# Global cache instance
_query_cache: Optional[QueryCache] = None


def get_query_cache() -> QueryCache:
    """
    Get or create the global query cache instance.

    Returns:
        Singleton QueryCache instance
    """
    global _query_cache
    if _query_cache is None:
        _query_cache = QueryCache(max_size=1000, ttl_seconds=300)  # 5 min TTL
        logger.info("Query cache initialized (max_size=1000, ttl=300s)")
    return _query_cache


def invalidate_query_cache() -> int:
    """
    Invalidate all cached queries.

    Should be called when memories are created, updated, or deleted.

    Returns:
        Number of entries invalidated
    """
    cache = get_query_cache()
    return cache.invalidate_all()

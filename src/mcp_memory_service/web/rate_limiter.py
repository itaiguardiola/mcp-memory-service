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
Rate limiting configuration for MCP Memory Service HTTP interface.

Uses slowapi for in-memory rate limiting to protect against abuse and brute force attacks.
"""

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded


def get_rate_limiter() -> Limiter:
    """
    Create and configure the rate limiter instance.

    Uses in-memory storage by default (no Redis required for single-instance deployments).
    For distributed deployments, consider configuring Redis storage.

    Returns:
        Configured Limiter instance
    """
    limiter = Limiter(
        key_func=get_remote_address,
        default_limits=["3600 per hour", "300 per minute"],  # RAG-friendly: 5 req/sec
        storage_uri="memory://",  # In-memory storage for single instance
        strategy="fixed-window",  # Can change to "moving-window" for more accurate limiting
        headers_enabled=True  # Add X-RateLimit-* headers to responses
    )
    return limiter


# Export commonly used rate limits
class RateLimits:
    """Common rate limit configurations for different endpoint types (optimized for RAG usage)."""

    # Authentication endpoints - stricter limits to prevent brute force
    AUTH = "20 per minute"

    # Search endpoints - high limits for RAG retrieval during AI conversations
    SEARCH = "120 per minute"  # 2 req/sec - suitable for active RAG sessions

    # Write operations - moderate limits to prevent spam
    WRITE = "100 per minute"

    # Read operations - very high limits for RAG memory retrieval
    READ = "300 per minute"  # 5 req/sec

    # Health checks - very high limits for monitoring
    HEALTH = "600 per minute"

    # Bulk operations - strict limits for resource-intensive operations
    BULK = "30 per minute"

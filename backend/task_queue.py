import os
import redis

REDIS_URL = os.getenv(
    "REDIS_URL",
    "redis://localhost:6380/0"
)

redis_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_timeout = 15, 
    socket_connect_timeout = 5
)

QUEUE_NAME = "taskflow:pending"


def enqueue_job(job_id: int, priority: int):
    redis_client.zadd(
        QUEUE_NAME,
        {str(job_id): priority}
    )


def dequeue_job():
    item = redis_client.bzpopmax(
        QUEUE_NAME,
        timeout=5
    )

    if item is None:
        return None

    _, job_id, priority = item
    return int(job_id)


def queue_size():
    return redis_client.zcard(QUEUE_NAME)
local key = KEYS[1]

local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local requested = tonumber(ARGV[3])

local redis_time = redis.call("TIME")

local now = tonumber(redis_time[1])
    + tonumber(redis_time[2]) / 1000000

local state = redis.call(
    "HMGET", key, "tokens", "updated_at"
)

local tokens = tonumber(state[1]) or capacity
local updated_at = tonumber(state[2]) or now

local elapsed = math.max(0, now - updated_at)

tokens = math.min(
    capacity,
    tokens + elapsed * refill_rate
)

local allowed = 0
local retry_after_ms = 0

if tokens >= requested then
    tokens = tokens - requested
    allowed = 1
else
    retry_after_ms = math.ceil(
        (requested - tokens) / refill_rate * 1000
    )
end

redis.call(
    "HSET",
    key,
    "tokens",
    tostring(tokens),
    "updated_at",
    tostring(math.max(now, updated_at))
)

local ttl = math.max(
    1,
    math.ceil(capacity / refill_rate) + 1
)

redis.call("EXPIRE", key, ttl)

return {
    allowed,
    math.floor(tokens),
    retry_after_ms
}

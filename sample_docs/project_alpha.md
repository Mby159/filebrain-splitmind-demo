# Project Alpha — 技术备忘

## 缓存策略

Project Alpha 的 API 网关后面使用 **Redis** 做热点响应缓存，TTL 默认 5 分钟。
写路径走主库；读路径先查 Redis，未命中再回源 PostgreSQL。

## 部署

- 区域：华东
- 容器编排：Kubernetes

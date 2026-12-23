# 书签岛

[简体中文](README.md) | [English](README.en.md) | [Français](README.fr.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

本地个人网址导航，使用 Python 标准库和 SQLite。无需安装依赖。

## 启动

在本目录执行：

```sh
python3 app.py
```

浏览器打开 http://127.0.0.1:8080 。首次访问创建账户，密码至少 8 位。之后使用该账户登录。每个账户分别管理自己的网址、分组、分类和常用标记。可用 `PORT=8081 python3 app.py` 修改端口。直接运行时服务默认只监听本机；本地测试多账户注册可用 `ALLOW_REGISTRATION=true python3 app.py` 显式开启。

## 使用

- 添加、编辑、删除网址，修改名称、网址、所属分组和分类，或标记为常用。
- 点击侧栏「管理分组与分类」，新建、重命名和删除分组与分类，也可将分类移到其他分组。含网址的分类需先移走网址，含分类的分组需先移走分类。
- 旧版数据库启动时自动迁移，原有分类归入默认分组，带分组路径的分类按路径拆分。
- 按分类浏览，搜索标题、网址和分类。
- 在「批量管理」中勾选并删除多条网址；「清空全部」需输入当前账户密码确认，会删除所有网址、分组和分类，但保留账户及个人设置。
- 从浏览器导出的 HTML 收藏夹导入，保留文件夹路径，重复网址自动跳过。
- 导出 HTML 收藏夹，按“分组 → 分类”生成嵌套文件夹，可在浏览器中再次导入；重新导入书签岛时会还原这两层结构。
- 数据保存在本目录的 `bookmarks.db`。备份时先停止应用，再复制该文件。
- 登录页默认显示项目 GitHub 仓库链接。可将 `GITHUB_REPOSITORY_URL` 环境变量设置为自己的仓库地址；设置为空时隐藏链接。
- 将 `.jpg`、`.jpeg`、`.png`、`.webp`、`.avif` 或 `.gif` 背景图放入项目根目录的 `background/`，单张不超过 12 MiB。没有可用图片时使用默认渐变背景；有多张时按文件名排序使用第一张。

本地直接运行时服务默认仅监听本机。公网部署请使用容器和 HTTPS 反向代理，不要直接把应用端口暴露到互联网。

## 容器运行

项目提供 Dockerfile 和 `compose.yaml`。推送到 `main` 或创建 `v*` 标签后，GitHub Actions 会先运行测试，再构建并发布镜像到 GitHub Container Registry。默认镜像为 `ghcr.io/guohuaxin123/bookmark-sland:latest`。首次发布后，如需匿名拉取，请在 GitHub Packages 中将该包设为 Public。

```sh
cp .env.example .env
docker network create proxy
docker compose up -d
docker compose logs -f bookmarks
```

Compose 使用已发布镜像，并将应用接入名为 `proxy` 的外部 Docker 网络；如代理使用其他网络名，请同步修改 `.env` 中的 `PROXY_NETWORK`。同一 Docker 网络内的反向代理可以通过 `bookmarks:8080` 访问应用；运行在宿主机上的代理可访问 `http://127.0.0.1:8080`。端口只绑定到宿主机回环地址，不直接对公网开放。仓库不绑定特定代理产品；请在代理中配置域名、TLS 证书，并将上游指向应用容器。

容器以非 root 用户运行、只读根文件系统、删除 Linux capabilities，并使用命名卷 `bookmarks-data` 持久化 SQLite 数据。健康检查地址为 `/health`。Compose 默认启用 `COOKIE_SECURE=true`，要求用户通过 HTTPS 访问；首次安装仍可创建第一个账户。创建管理员账户后，默认 `ALLOW_REGISTRATION=false`，如确实需要公开注册再显式改为 `true`。不要将 `COOKIE_SECURE` 关闭后部署到公网。

反向代理需保留外部 `Host`，并正确处理 `X-Forwarded-Proto: https` 等转发头；应用不会盲目信任这些头。建议在代理层配置登录请求限速、请求体大小限制（导入接口最大约 8 MB），并仅允许必要的 HTTPS 入口。请勿直接暴露容器的 8080 端口，也不要在不可信用户之间共用开放注册实例。

Compose 将项目根目录的 `background/` 以只读方式挂载到容器；放入或替换图片后刷新登录页即可生效。可在 `.env` 中设置 `GITHUB_REPOSITORY_URL` 自定义仓库链接。使用 `docker compose pull && docker compose up -d` 拉取并部署新版本。

停止服务可执行 `docker compose down`。命名卷默认保留。迁移已有数据前，请先备份数据库并停止写入。已有本地 `bookmarks.db` 不会自动导入容器卷；请先备份，再按 SQLite/Docker 卷方式迁移。

仓库提供通用容器入口，不包含域名、TLS 证书或反向代理配置；这些由部署环境提供。

## AI 智能分类

在首页点击「AI 设置」，选择模型接入方式并填写模型 ID 和所需密钥。

- OpenAI Responses 和 OpenAI 兼容接口支持自定义基础地址，可接入提供兼容接口的模型服务。
- Claude 和 Gemini 使用各自的原生接口，经书签岛服务器转发。
- Ollama 使用原生 /api/chat。基础地址默认为 http://localhost:11434，指访问页面的设备。兼容接口和 Ollama 由浏览器直接调用，服务需支持浏览器跨域访问。

联网搜索可选择关闭、模型自带搜索或独立 Tavily 搜索。自带搜索要求所选模型支持对应服务商的搜索工具，目前提供 Responses 和 Gemini 选项。Tavily 需要单独的 API 密钥，搜索结果会交给所选模型分类。搜索和模型调用可能分别计费。

添加或编辑网址时点击「AI 推荐分类」。导入后可选择生成分类建议，也可在首页使用「智能整理」。建议可修改后应用。

密钥保存在浏览器 sessionStorage，退出书签岛账户时清除书签岛的 AI 配置及页面中的账户数据。不同设备需分别配置。网址、标题和现有分类会发送给所选模型服务；启用独立搜索时，网址和标题也会发送给搜索服务。

## 个人设置

首页右上角的「个人设置」按账户保存并跨设备同步，包括昵称、首页名称、主题、主题色、卡片密度和列数、卡片悬浮效果、排序、打开方式、默认分组与分类、搜索引擎，以及常用、最近访问和高频网址展示开关。

登录页和个人设置均可切换简体中文、English、Français、日本語、한국어；语言偏好按账户同步，AI 分类建议也会使用当前界面语言。

手动排序时可在分类卡片上使用上下箭头调整顺序。访问统计仅记录从导航页点击网址的行为。搜索框输入内容后可点击「网页搜索」或按回车使用所选搜索引擎。

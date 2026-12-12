# 季伯 · Jibo Repo

基于 GitHub Pages 的平铺式 APT 越狱源。无前端依赖，Python 标准库生成索引，GitHub Actions 自动测试与发布。

**源地址 / 网页**：<https://xiaohuoche1.github.io/jibo-repo/>

**上传插件**：[debs/](https://github.com/xiaohuoche1/jibo-repo/tree/main/debs)

**构建状态**：[Actions](https://github.com/xiaohuoche1/jibo-repo/actions/workflows/pages.yml)

## 添加到包管理器

复制完整的源地址，在 Sileo、Zebra 或 Cydia 的软件源页面添加。也可在源首页点击对应按钮。

APT sources.list 的平铺源格式：

```text
deb https://xiaohuoche1.github.io/jibo-repo/ ./
```

不要省略 `/jibo-repo/`，也不要给 `./` 追加 `main`。

## 上传和更新插件

1. 进入 `debs/`，点击 **Add file → Upload files**。
2. 上传 `.deb` 并提交到 **main**。
3. 等待 **Actions → Build and publish jailbreak repository** 全部变绿。
4. 在设备的包管理器中刷新软件源。

每次推送自动重建 `Packages`、`Packages.gz`、`Packages.bz2`、`Packages.xz`、`Release`、软件包列表及 HTML 详情页。网页与索引在同一 Pages 部署中发布。

- deb 必须放在 `debs/` 第一层。当前没有内置插件或演示包。
- 文件名仅使用 ASCII 字母、数字、点、下划线、加号、波浪线和连字符。
- 本项目将单包限制为 **95 MiB**，避免触及 GitHub 单文件限制；不要对 `debs/` 使用 Git LFS。
- `Package + Version + Architecture` 组合不能重复；不同版本或架构可以共存。
- 升级时更新 deb 的 `Version`，不要用同版本覆盖不同内容。
- Pages 适合轻量源；站点、带宽和仓库均受 GitHub 的平台限制，不是无限容量下载服务。

## 架构声明

| deb 的 Architecture | 常见用途 |
| --- | --- |
| `iphoneos-arm` | Rootful |
| `iphoneos-arm64` | 标准 Rootless |
| `iphoneos-arm64e` | RootHide 打包约定 |
| `all` | 架构无关的软件包 |

这里只读取包声明，不修改包内二进制、依赖、路径或签名。RootHide 的包架构不等同于 Mach-O 的 arm64e 切片。能加入源不代表每款插件都兼容当前设备或包管理器。

## 修改源名称和图标

- `repo.json`：名称、说明、APT Origin/Label 和架构配置。`hideDepictions: true` 会从生成的 Packages 中移除 Depiction、SileoDepiction、NativeDepiction，不自动添加介绍页链接；不修改 deb、说明文字或网页，也不将公开仓库变为私密。
- `site/CydiaIcon.png`：512×512 源图标。
- `site/icon.svg`：图标矢量源文件。
- `site/`：首页、使用指南、详情页样式与脚本。

修改名称时，推荐同步修改 `site/` 中的标题和静态指南；动态首页名称与软件包数据会从 `repo-data.json` 读取。

工作流通过 `configure-pages` 输出获取正式站点地址，优先于 `repo.json` 中的本地默认地址。如需自定义域名，在仓库 **Settings → Pages** 配置域名和 HTTPS，再运行工作流。

## 本地构建

需要 Python 3.10+、`dpkg`、`dpkg-deb`；不需要 pip 包。

```sh
# Ubuntu / Debian
sudo apt-get update && sudo apt-get install -y python3 dpkg
# Alpine: apk add python3 dpkg

python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 scripts/verify.py public
python3 -m http.server 8000 --directory public
```

访问 <http://localhost:8000/>。生成目录 `public/` 不提交到 Git；Actions 会重新构建。构建只读包元数据，不安装或执行 deb 的维护脚本。

## GPG 签名（可选）

默认发布**未签名**的 Release，但提供完整下载哈希。严格要求签名的客户端需要先配置签名并信任公钥；哈希本身不能证明仓库身份。

若有自己的专用 APT 签名密钥，在仓库 **Settings → Secrets and variables → Actions** 添加：

- `APT_SIGNING_KEY`：ASCII-armored OpenPGP **私钥**全文。
- `APT_SIGNING_PASSPHRASE`：私钥密码，没有密码时可不设。

仅使用专门的仓库签名密钥，不要使用个人主密钥。私钥只放在 Secrets，不要提交文件或打印到日志。工作流会生成 `InRelease`、`Release.gpg`、公开的 `repo-key.asc` / `repo-key.gpg`。私钥不会进入 Pages artifact。用户仍需通过其包管理器支持的方式信任公钥。

私钥配置异常会使构建失败，不会悄悄降级为未签名发布。

## 排错

- **Pages 404**：Settings → Pages → Source 应为 **GitHub Actions**；检查 Actions 的首次部署是否通过。
- **网页正常但加源失败**：分别访问根目录的 `Release` 与 `Packages.gz`，检查完整源地址和客户端的签名策略。
- **上传包后没显示**：确认提交到 main、包在 debs 第一层、文件名和控制字段有效，再查看 Actions 错误。
- **依赖或架构不匹配**：修正软件包本身；仓库不会自动转换包。

## 项目结构

```text
.github/workflows/pages.yml  自动测试、构建、发布
repo.json                   源配置
debs/                       上传待发布的插件
scripts/build.py            APT 和网页数据生成
scripts/sign.py             可选 GPG 签名
scripts/verify.py           索引和软件包哈希校验
site/                       网页与源图标
tests/                      自动测试
```

## 首次发布 / 重建仓库

这是已配置项目的维护说明，不需要日常重复操作：

1. 建立公开仓库并上传上述文件。
2. Settings → Pages → Build and deployment → Source 选择 **GitHub Actions**。
3. Actions 中手动运行本项目工作流，或推送一个新提交。

官方说明：[GitHub Pages 自定义工作流](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)。

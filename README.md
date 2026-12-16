# Blog — 个人博客系统（Django）

项目三 Web 开发作业：基于 Django 的个人博客 **Blog**。站点同时保留原有的个人作品集页面（带旋转玻璃方块的首页与三个项目详情页），并新增完整的博文系统：公开阅读、账号登录、发布与按作者编辑。

- Django 项目名：`Blog`（包目录 `Blog/`）
- App 名：`blogs`
- 数据模型：`BlogPost`（`title` / `text` / `date_added` / `owner`）
- 运行环境：Python 3.10+（在 3.13.14 上验证）、Django 5.2.20（`requirements.txt` 固定版本）
- 数据库：SQLite（`db.sqlite3`，由迁移自动创建并写入初始账号与两篇文章）

## 本地运行

仓库里不包含数据库文件，任何人在自己的电脑上克隆后按下面步骤从零生成即可：

```bash
git clone https://github.com/Ressian/Blog.git
cd Blog
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS / Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate          # 建表 + 写入初始账号（mina / kai）与两篇初始博文
python manage.py runserver
```

`runserver` 启动后，在**运行该命令的这台电脑**上打开以下地址（`127.0.0.1` 是本机回环地址，不是公网链接，别人无法远程访问；若部署到服务器，请换成服务器域名）：

- 博文首页（公开）：<http://127.0.0.1:8000/journal/>
- 作品集首页：<http://127.0.0.1:8000/>
- 管理后台：<http://127.0.0.1:8000/admin/>

> 首次运行必须先执行 `python manage.py migrate`；该命令会自动建表并写入两个演示账号与两篇初始博文，无需手工导入数据。
> 如需重置数据库，删除本地生成的 `db.sqlite3` 后重新执行 `python manage.py migrate`。

## 账号

| 用户名 | 密码           | 角色 | 说明 |
|--------|----------------|------|------|
| `mina` | `MinaBlog!2026` | 超级用户（superuser / staff） | 两篇初始博文的作者；可在 `/admin/` 录入、修改任何博文。博客署名使用笔名 **Lin**（`first_name="Lin"`），所以页面署名显示为 Lin，登录后右上角显示账号 `mina`。 |
| `kai` | `KaiBlog!2026` | 普通用户 | 用于验证越权：登录后可发自己的博文，但打开 Mina 的博文编辑页会得到 403。 |

两个账号都由数据迁移创建，密码经 Django 的 `make_password` 哈希存储；`/admin/` 仅 `mina` 可进入。

## 作业要求对照

| 要求 | 实现 |
|------|------|
| 创建项目 `Blog`、app `blogs` | `Blog/settings.py`（`ROOT_URLCONF = "Blog.urls"`）、`blogs/` |
| 模型 `BlogPost`：`title` / `text` / `date_added` / `owner` | `blogs/models.py`，`owner` 外键指向 `settings.AUTH_USER_MODEL`，按 `-date_added, -pk` 倒序 |
| 超级用户在 admin 录入最初 2 篇短文 | `blogs/admin.py` 注册 `BlogPost`（列表显示标题 / 作者 / 时间）；新增表单作者留空时默认取当前登录用户；迁移 `0002_seed_blog.py` 预置两篇初始博文 |
| 新建文章表单：输入标题和正文，自动把登录用户设为 `owner` | `PostForm`（`blogs/forms.py`）+ `post_create` 视图（`@login_required`，保存前 `post = form.save(commit=False); post.owner = request.user; post.save()`） |
| 编辑文章表单：加载已有标题正文，保存时更新同一条记录 | `PostForm(instance=post)` + `post_edit` 视图，保存后重定向到详情页，刷新仍为新内容 |
| 访客可读全部文章 | `/journal/`、`/journal/<pk>/` 无需登录；匿名访问不显示写作 / 编辑按钮 |
| 访客尝试新增或编辑需强制登录 | `@login_required` 重定向 `/accounts/login/?next=…`，GET/POST 都不会写入 |
| 作者本人（Mina）可发布并修改标题 | 作品所有者校验 `post.owner_id == request.user.id` |
| 其他账号（Kai）编辑他人博文被拒绝 | 在绑定表单之前校验，直接返回 `blogs/403.html`（HTTP 403），原记录不变 |

## 路由表

| 地址 | 说明 | 访问权限 |
|------|------|----------|
| `/`、`/index.html` | 作品集首页（旋转玻璃方块 hero + 项目 + About + 订阅页脚） | 公开 |
| `/face-score-app.html`、`/project1-numpy-student.html`、`/project2.html`、`/project.css` | 三个项目详情页 | 公开 |
| `/journal/` | 博文首页：作者介绍 + 按日期倒序的全部博文（标题、日期、摘要、阅读时长） | 公开 |
| `/journal/<pk>/` | 博文详情：标题、分类标签、发布日期、正文全文（目录 + 内联 SVG 图表） | 公开 |
| `/journal/new/` | 新建博文 | 仅登录 |
| `/journal/<pk>/edit/` | 编辑博文 | 仅登录且为作者本人，否则 403 |
| `/accounts/login/`、`/accounts/logout/`、`/accounts/signup/` | 登录 / 退出 / 注册 | 公开 |
| `/admin/` | Django 管理后台 | staff / superuser |
| `/assets/<file>` | 全站公用静态资源（`flow.js` / `flow.css`、校徽院徽） | 公开 |

## 权限与安全实现要点

- **登录保护**：`post_create`、`post_edit` 使用 `@login_required`，`LOGIN_URL = "/accounts/login/"`，登录页带隐藏 `next` 字段，登录后回到原本想访问的页面。
- **作者不可伪造**：`PostForm.Meta.fields = ["title", "text"]`，`owner` 不来自表单；创建时由 `post = form.save(commit=False); post.owner = request.user` 写入，编辑时 `owner` 保持不变，`date_added` 也不被修改。
- **越权在表单之前拦截**：`post_edit` 取到文章后先判断 `post.owner_id != request.user.id`，不相等就渲染 403 页面并返回 `status=403`，请求数据从未进入表单或模型。
- **CSRF**：所有 POST 表单带 `{% csrf_token %}`，Django 默认开启 CSRF 校验；测试用 `Client(enforce_csrf_checks=True)` 验证缺少 token 的 POST 返回 403 且不写库。
- **后台录入**：`/admin/` 仅 staff / superuser 可进；新增博文时 `owner` 可留空，由 admin 表单取当前登录用户，选择其他作者时以所选为准。
- **输出转义**：模板自动转义；文章正文由 `blogs/render.py` 先整体转义，再只放行少量安全标记（`##` 标题、`>` 引用、`-` 列表、`**加粗**`、行内代码、`[文字](链接)`、内置 SVG 图表），不会执行用户提交的 HTML / 脚本。
- **测试覆盖**：`blogs/tests.py` 共 27 个测试（6 个测试类），覆盖公开阅读与日期倒序、越权 403、匿名重定向、作者编辑、表单校验、CSRF 拒绝、登录 / 退出 / 注册、后台录入与作业场景。

## 目录结构

```
blog/
├─ manage.py
├─ requirements.txt
├─ README.md
├─ db.sqlite3                   # 首次 migrate 时本地生成（不纳入版本库）
├─ Blog/                        # Django 项目包
│  ├─ settings.py               # 配置：模板目录、静态资源、时区 Asia/Shanghai、ALLOWED_HOSTS
│  ├─ urls.py                   # 根路由：静态页面 + /journal/ + /accounts/ + /admin/ + /assets/
│  ├─ wsgi.py  asgi.py
├─ blogs/                       # 博客 app
│  ├─ models.py                 # BlogPost + topic / intro / deck / read_minutes / hero_key / author_name
│  ├─ forms.py                  # PostForm、JournalLoginForm、SignupForm
│  ├─ views.py                  # post_list / post_detail / post_create / post_edit / signup / 403 / 404
│  ├─ urls.py                   # /journal/ 路由
│  ├─ admin.py                  # BlogPost 管理配置（列表 / 筛选 / 搜索，新增时作者可留空取当前用户）
│  ├─ render.py                 # 正文安全渲染 + 内联 SVG 图表注册表
│  ├─ seed_data.py              # 初始账号与两篇文章（供迁移使用）
│  ├─ templates/                # base、post_list、post_detail、post_edit、403、404、登录注册、exhibits/*
│  ├─ static/journal.css        # 博客视觉系统（黑白、响应式、打印友好）
│  ├─ migrations/               # 0001_initial、0002_seed_blog、0003_notes_wording、0004_mina_account
│  └─ tests.py                  # 27 个自动化测试（6 个测试类）
├─ assets/                      # flow.js / flow.css（滚动神经网络背景）、szu-logo.png、ai-college-logo.png
├─ index.html, face-score-app.html, project1-numpy-student.html, project2.html, project.css
├─ report/                      # PDF 报告与生成材料（截图、LaTeX 源、Overleaf 上传包）
│  ├─ 项目三_Blog_实验报告.pdf     # 最终提交版（深圳大学实验报告 LaTeX 模板，11 页）
│  ├─ 项目三_Blog_实验报告.zip     # Overleaf 直接上传包（main.tex + figs/）
│  ├─ szu-latex/                # LaTeX 源文件：main.tex、figs/、main.pdf
│  └─ shots/                    # 报告原始截图（公开列表、Mina 编辑成功、Kai 被拒 403、后台等）
└─ shots/                       # 开发期间的页面验证截图（未纳入版本库）
```

## 两篇初始博文

1. **What the face scorer learned from missing its target** — 基于 `face-score-app`：68.09% hit@0.5 对 80% 目标、MAE 0.42、Pearson 0.914、三类权重对比、四道输入闸门、MEBeauty 31.62% 与标注一致率 33.4%。
2. **Rebuild the encoder, draw the boundary: two ways to see a model** — 基于 `project1-numpy-student` 与 `project2`：OpenCLIP ViT-B/32 的纯 NumPy 形状链（`[B,3,224,224] → [B,49,3072] → … → [B,512]`），Iris 决策边界与 300 轮学习回放（26.7% → 68.9% → 91.1%）。

正文以纯文本保存在 `text` 字段，支持少量写作标记：`## 小节标题`、`> 引用`、`- 列表`、`**加粗**`、`` `代码` ``、`[文字](链接)`、`[[hero:key]]`（头图）与 `[[exhibit:key]]`（内联图表）。

## 测试与自检

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
# System check identified no issues (0 silenced).
# No changes detected
# Ran 27 tests in ~4.6s — OK
```

- 测试用独立的临时 SQLite 数据库，会先完整执行全部迁移（含种子数据），不会改动本地 `db.sqlite3`。
- 新增或修改代码后，`makemigrations --check --dry-run` 返回 `No changes detected` 说明模型与迁移一致。

## 报告

`report/项目三_Blog_实验报告.pdf`（11 页，正文 9 页）按深圳大学实验报告模板（XeLaTeX，`report/szu-latex/main.tex`）排版：实验目的、实验概述、实现细节、实验结果、讨论与总结，附批阅页；包含页面跳转流程图、架构图，以及作业要求的全部运行截图（公开首页的日期博文列表、访客被要求登录、Mina 编辑成功与刷新保留、Kai 编辑被拒 403、后台管理）。

- Overleaf：新建项目 → Upload Project，上传 `report/项目三_Blog_实验报告.zip`（约 0.6 MB，8 张截图已压成 900px 内的 JPEG），编译器选择 **XeLaTeX**。
- 本地编译：在 `report/szu-latex/` 下执行 `xelatex main.tex` 两次（`remember picture` 批阅页需要第二遍定位）。
- 封面上的学号需按实际情况在 `main.tex` 中填写后重新编译（专业已填为人工智能）。

## 环境变量

均可选：`DJANGO_DEBUG=0`（默认 1，本地开发用）、`DJANGO_SECRET_KEY=…`、`DJANGO_ALLOWED_HOSTS=host1,host2`。正式部署请关闭 DEBUG、换新密钥并执行 `python manage.py collectstatic`。

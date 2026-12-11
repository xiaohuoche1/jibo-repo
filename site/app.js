'use strict';
const $ = (selector) => document.querySelector(selector);
const archName = (arch) => ({'iphoneos-arm':'Rootful','iphoneos-arm64':'Rootless','iphoneos-arm64e':'RootHide','all':'通用'})[arch] || arch;
const sizeLabel = (n) => n < 1048576 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1048576).toFixed(1)} MB`;
let toastTimer;
function toast(message) {
  const box = $('#toast');
  if (!box) return;
  box.textContent = message; box.classList.add('visible');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => box.classList.remove('visible'), 2600);
}
function node(tag, className, text) {
  const e = document.createElement(tag);
  if (className) e.className = className;
  if (text !== undefined) e.textContent = text;
  return e;
}
async function copyText(value) {
  try {
    await navigator.clipboard.writeText(value);
    toast('源地址已复制');
  } catch (_) {
    const field = $('#source-url');
    if (field) {
      field.focus(); field.select(); field.setSelectionRange(0, field.value.length);
      try { if (document.execCommand('copy')) { toast('源地址已复制'); return; } } catch (_) {}
    }
    toast('请长按源地址，手动复制');
  }
}
function packageCard(pkg) {
  const link = node('a', 'package-card');
  link.href = `package.html?id=${encodeURIComponent(pkg.id)}&arch=${encodeURIComponent(pkg.architecture)}&version=${encodeURIComponent(pkg.version)}`;
  const top = node('div', 'package-card-top');
  const icon = node('img'); icon.src = 'CydiaIcon.png'; icon.alt = ''; icon.loading = 'lazy';
  const label = node('div'); label.append(node('h3', '', pkg.name), node('span', 'version', pkg.version));
  top.append(icon, label);
  const meta = node('div', 'package-meta');
  meta.append(node('span', 'arch-badge', archName(pkg.architecture)), node('span', '', sizeLabel(pkg.size)));
  link.append(top, node('p', '', pkg.summary), meta);
  return link;
}
function setupList(packages) {
  const list = $('#package-list');
  if (!list) return;
  let currentArch = '';
  const empty = $('#empty-state');
  const draw = () => {
    const query = $('#search').value.trim().toLowerCase();
    const filtered = packages.filter(p => (!currentArch || p.architecture === currentArch || p.architecture === 'all') &&
      [p.name, p.id, p.summary].join(' ').toLowerCase().includes(query));
    list.replaceChildren(...filtered.map(packageCard));
    empty.hidden = filtered.length !== 0;
    if (packages.length) {
      empty.querySelector('h3').textContent = '没有找到匹配的软件包';
      empty.querySelector('p').textContent = '试试其他关键词，或切换架构筛选。';
    }
  };
  $('#search').addEventListener('input', draw);
  document.querySelectorAll('[data-arch]').forEach(button => button.addEventListener('click', () => {
    currentArch = button.dataset.arch;
    document.querySelectorAll('[data-arch]').forEach(b => b.classList.toggle('active', b === button));
    draw();
  }));
  draw();
}
function renderDetail(packages) {
  const target = $('#package-detail');
  if (!target) return;
  const params = new URLSearchParams(location.search);
  const choices = packages.filter(p => p.id === params.get('id'));
  const pkg = choices.find(p => p.architecture === params.get('arch') && p.version === params.get('version')) || choices[0];
  target.replaceChildren();
  if (!pkg) { target.append(node('h1', '', '未找到软件包'), node('p', '', '该软件包尚未上架，或已从仓库移除。')); return; }
  document.title = `${pkg.name} · 季伯源`;
  const meta = node('div', 'detail-meta');
  meta.append(node('span', 'arch-badge', pkg.version), node('span', 'arch-badge', archName(pkg.architecture)), node('span', 'arch-badge', pkg.section));
  const download = node('a', 'download', `下载 deb · ${sizeLabel(pkg.size)}`);
  download.href = pkg.filename; download.setAttribute('download', '');
  target.append(node('div', 'eyebrow', pkg.id), node('h1', '', pkg.name), meta, node('p', '', pkg.summary));
  if (pkg.description) target.append(node('pre', '', pkg.description));
  target.append(node('p', '', `作者 / 维护者：${pkg.author}`), download);
  if (pkg.depends) target.append(node('h2', '', '依赖'), node('pre', '', pkg.depends));
  target.append(node('h2', '', 'SHA-256'), node('pre', 'hash', pkg.sha256),
    node('p', '', '架构与依赖来自软件包声明；仓库不会自动转换插件，安装前请确认系统与越狱环境兼容。'));
}
async function init() {
  const response = await fetch('repo-data.json', {cache: 'no-cache'});
  if (!response.ok) throw new Error('HTTP ' + response.status);
  const {repo, packages} = await response.json();
  document.querySelectorAll('[data-repo-name]').forEach(e => e.textContent = repo.name);
  if ($('#repo-description')) $('#repo-description').textContent = repo.description;
  const configured = Boolean(repo.configured && /^https:\/\//.test(repo.url));
  if ($('#repo-status')) $('#repo-status').textContent = configured ? '仓库地址已配置' : '本地预览 · 尚未发布';
  if ($('#source-url')) $('#source-url').value = configured ? repo.url : '尚未绑定 GitHub Pages 地址';
  if ($('#copy-source')) $('#copy-source').addEventListener('click', () => configured ? copyText(repo.url) : toast('先连接 GitHub 并完成发布'));
  if ($('#source-disclaimer') && !configured) $('#source-disclaimer').textContent = '本地预览：完成 GitHub 发布后，一键添加才可用。';
  const links = {
    sileo: 'sileo://source/' + repo.url,
    zebra: 'zbra://sources/add/' + repo.url,
    cydia: 'cydia://url/https://cydia.saurik.com/api/share#?source=' + encodeURIComponent(repo.url)
  };
  Object.entries(links).forEach(([manager, href]) => {
    const el = $('#add-' + manager); if (!el) return;
    if (configured) { el.href = href; el.removeAttribute('aria-disabled'); }
    else el.addEventListener('click', e => {e.preventDefault(); toast('此源尚未发布，请先完成 GitHub 配置');});
  });
  if ($('#package-count')) $('#package-count').textContent = String(packages.length).padStart(2, '0');
  if ($('#build-time')) $('#build-time').textContent = '索引生成于 ' + new Date(repo.builtAt).toLocaleString('zh-CN', {hour12: false});
  if ($('#integrity-label')) $('#integrity-label').textContent = repo.signed ? 'GPG 已签名 · SHA-256 校验' : 'SHA-256 校验 · 当前未启用 GPG 签名';
  if ($('#public-key-link')) $('#public-key-link').hidden = !repo.signed;
  setupList(packages); renderDetail(packages);
}
init().catch(error => {
  const el = $('#load-error') || $('#package-detail');
  if (el) { el.hidden = false; el.textContent = '读取源数据失败。请刷新，或检查 repo-data.json 是否已随网页发布。'; }
  if ($('#repo-status')) $('#repo-status').textContent = '数据暂时不可用';
  console.error('Repository data unavailable:', error.message);
});

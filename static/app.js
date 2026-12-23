const $ = id => document.getElementById(id);
const supportedLanguages = ['zh-CN','en','fr','ja','ko'];
const localeCache = {};
let currentLanguage = 'zh-CN', messages = {};
let groups = [], taxonomy = [], taxEdit = null;
const defaultPrefs = {nickname:'',homeTitle:'我的网址导航',theme:'system',accent:'violet',density:'comfortable',columns:'auto',cardHover:'soft',language:'zh-CN',sort:'manual',openMode:'new',defaultGroup:'默认分组',defaultCategory:'',showRecent:true,showFrequent:false,showPinned:true,searchEngine:'bing'};
let prefs = {...defaultPrefs};
let links = [], current = 'all', editing = null, setup = false, registering = false, timer;
let bulkMode = false, selectedLinks = new Set(), visibleLinks = [];
function t(key, values={}) {
  return (messages[key] || key).replace(/\{(\w+)\}/g,(match,name)=>values[name] ?? match);
}
function applyTranslations() {
  if (!staticTextNodes) {
    const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
    staticTextNodes=[];
    while (walker.nextNode()) {
      const node=walker.currentNode, parent=node.parentElement;
      if (parent && !parent.closest('script,style,textarea')) staticTextNodes.push({node,source:node.nodeValue});
    }
  }
  for (const {node,source} of staticTextNodes) {
    const trimmed=source.trim();
    if (trimmed && messages[trimmed]) node.nodeValue=source.replace(trimmed,t(trimmed));
  }
  document.querySelectorAll('[data-i18n]').forEach(node=>{node.textContent=t(node.dataset.i18n);});
  document.querySelectorAll('[data-i18n-placeholder]').forEach(node=>{node.placeholder=t(node.dataset.i18nPlaceholder);});
  document.querySelectorAll('[data-i18n-title]').forEach(node=>{node.title=t(node.dataset.i18nTitle);});
  $('authLanguage').value=currentLanguage;
  if (!$('auth').hidden) updateAuthText();
}
let staticTextNodes=null;
function updateAuthText() {
  const creatingAccount=setup || registering;
  $('authHint').textContent=setup ? t('首次使用，请创建你的个人账户。') : registering ? t('创建独立账户，管理自己的网址导航。') : t('登录以进入你的个人导航。');
  $('authButton').textContent=setup ? t('创建账户并进入') : registering ? t('注册并进入') : t('登录');
  $('usernameLabel').textContent=t(creatingAccount ? '用户名' : '用户名或邮箱');
  $('emailField').hidden=!creatingAccount;
  $('email').required=creatingAccount;
  $('password').autocomplete=creatingAccount ? 'new-password' : 'current-password';
  $('authToggle').hidden=setup;
  $('authToggle').textContent=registering ? t('已有账户，返回登录') : t('注册新账户');
}
async function setLanguage(language) {
  const selected=supportedLanguages.includes(language) ? language : 'zh-CN';
  if (!localeCache[selected]) {
    const response=await fetch('/locales/'+selected+'.json');
    if (!response.ok) throw new Error(t('无法加载语言文件：{language}',{language:selected}));
    localeCache[selected]=await response.json();
  }
  currentLanguage=selected; messages=localeCache[selected];
  document.documentElement.lang=selected;
  applyTranslations();
}
function localizedError(message) {
  const status=message?.match(/^服务商返回 HTTP (\d+)$/);
  return status ? t('服务商返回 HTTP {code}',{code:status[1]}) : t(message || '操作失败');
}
async function api(path, data, signal) {
  const res = await fetch('/api/' + path, data === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal});
  const result = await res.json();
  if (!res.ok) throw new Error(localizedError(result.error));
  return result;
}
function toast(message) {
  $('toast').textContent = message; $('toast').style.display = 'block';
  clearTimeout(timer); timer = setTimeout(() => $('toast').style.display = 'none', 2800);
}
function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
}
function createGithubLink() {
  const link=el('a','auth-github'); link.id='githubLink'; link.hidden=true;
  link.target='_blank'; link.rel='noopener noreferrer';
  const mark=el('span','auth-github-mark','GH'); mark.setAttribute('aria-hidden','true');
  const label=el('span','','访问 GitHub 仓库'); label.dataset.i18n='访问 GitHub 仓库';
  const arrow=el('span','auth-github-arrow','↗'); arrow.setAttribute('aria-hidden','true');
  link.append(mark,label,arrow); $('auth').append(link);
  return link;
}
const githubLink=createGithubLink();
function applyBranding(branding={}) {
  githubLink.hidden=!branding.githubUrl;
  if (branding.githubUrl) githubLink.href=branding.githubUrl;
  githubLink.setAttribute('aria-label',t('访问 GitHub 仓库'));
  const auth=$('auth');
  if (branding.backgroundUrl) {
    auth.style.setProperty('--auth-background-image',`url("${branding.backgroundUrl}")`);
    auth.classList.add('has-background');
  } else {
    auth.style.removeProperty('--auth-background-image');
    auth.classList.remove('has-background');
  }
}
async function refresh() {
  const state = await api('state');
  await setLanguage(state.user ? state.preferences.language : currentLanguage);
  applyBranding(state.branding);
  $('auth').hidden = !!state.user; $('shell').hidden = !state.user;
  if (!state.user) {
    setup = state.setup;
    registering = false;
    updateAuthText();
    $('authError').textContent = '';
    return;
  }
  aiUser = state.user;
  links = state.links; groups = state.groups; taxonomy = state.categories; prefs = {...prefs,...state.preferences}; applyPrefs();
  selectedLinks = new Set([...selectedLinks].filter(id=>links.some(link=>link.id===id)));
  $('userName').textContent = prefs.nickname || state.user; $('avatar').textContent = (prefs.nickname || state.user)[0].toUpperCase();
  render();
}
function categories() { return [...new Set(taxonomy.map(c=>c.name))].sort((a,b)=>a.localeCompare(b,currentLanguage)); }
const catKey = (g,c) => 'cat:'+JSON.stringify([g,c]);
function options(values) { return values.map(v=>{const o=el('option');o.value=v;return o;}); }
function hideUrlTooltip() { $('urlTooltip').hidden=true; }
function showUrlTooltip(target, text) {
  const tooltip=$('urlTooltip');
  tooltip.textContent=text;
  tooltip.hidden=false;
  const targetRect=target.getBoundingClientRect(), tooltipRect=tooltip.getBoundingClientRect();
  const margin=12, gap=8;
  const left=Math.max(margin,Math.min(targetRect.left,window.innerWidth-tooltipRect.width-margin));
  let top=targetRect.bottom+gap;
  if (top+tooltipRect.height>window.innerHeight-margin) top=targetRect.top-tooltipRect.height-gap;
  tooltip.style.left=left+'px'; tooltip.style.top=Math.max(margin,top)+'px';
}
function navButton(label, icon, key, count) {
  const b = el('button','navitem' + (current === key ? ' active' : ''));
  b.append(el('span','',icon),el('span','',label),el('span','count',count));
  b.onclick = () => { current = key; render(); };
  return b;
}
function render() {
  hideUrlTooltip();
  const cats = categories();
  $('nav').replaceChildren(navButton(t('全部书签'),'▦','all',links.length),navButton(t('常用网址'),'★','favorites',links.filter(l=>l.favorite).length));
  $('categories').replaceChildren();
  for (const g of groups) {
    const block = el('div','sidegroup');
    block.append(el('div','groupname',g));
    for (const c of taxonomy.filter(c=>c.group_name===g)) {
      block.append(navButton(c.name,'▱',catKey(g,c.name),links.filter(l=>l.group_name===g && l.category===c.name).length));
    }
    $('categories').append(block);
  }
  const label = current === 'all' ? t('全部书签') : current === 'favorites' ? t('常用网址') : JSON.parse(current.slice(4)).join(' / ');
  $('crumb').textContent = label;
  $('heading').textContent = current === 'all' ? (prefs.homeTitle === defaultPrefs.homeTitle ? t('我的网址导航') : prefs.homeTitle) : label;
  const query = $('search').value.trim().toLowerCase();
  $('webSearch').hidden=!query;
  const shown = links.filter(l => (current === 'all' || (current === 'favorites' && l.favorite) || current === catKey(l.group_name,l.category)) && (l.title+' '+l.url+' '+l.group_name+' '+l.category).toLowerCase().includes(query));
  visibleLinks = shown;
  $('bulkActions').hidden=!bulkMode;
  $('bulkToggle').textContent=bulkMode?t('退出批量'):t('批量管理');
  $('bulkCount').textContent=t('已选 {count} 条',{count:selectedLinks.size});
  $('bulkSelectAll').disabled=!shown.length;
  $('bulkDelete').disabled=!selectedLinks.size;
  renderQuick(query);
  const content = $('content'); content.replaceChildren();
  if (!shown.length) {
    content.append(el('div','empty',query ? t('没有找到匹配的网址。') : t('这里还没有网址。添加网址或导入浏览器书签，开始整理你的导航。'))); return;
  }
  for (const key of [...new Set(shown.map(l=>catKey(l.group_name,l.category)))].sort()) {
    const [group,cat] = JSON.parse(key.slice(4));
    const items = sortLinks(shown.filter(l=>l.category===cat && l.group_name===group));
    const section = el('section','group'), head = el('div','grouphead'), grid = el('div','grid');
    head.append(el('h2','',group+' / '+cat),el('span','badge',t('{count} 个',{count:items.length})));
    for (const l of items) {
      grid.append(makeCard(l, items, bulkMode));
    }
    section.append(head,grid); content.append(section);
  }
}
function openEditor(l) {
  $('editError').textContent='';
  editing = l ? l.id : null;
  $('editTitle').textContent = l ? t('编辑网址') : t('添加网址');
  $('title').value = l ? l.title : ''; $('url').value = l ? l.url : '';
  $('group').value = l ? l.group_name : current.startsWith('cat:') ? JSON.parse(current.slice(4))[0] : prefs.defaultGroup===defaultPrefs.defaultGroup ? t('默认分组') : prefs.defaultGroup;
  $('category').value = l ? l.category : current.startsWith('cat:') ? JSON.parse(current.slice(4))[1] : prefs.defaultCategory;
  $('groupList').replaceChildren(...options(groups));
  $('favorite').checked = l ? !!l.favorite : false;
  $('remove').hidden = !l;
  $('categoryList').replaceChildren(...categories().map(c=>{const o=el('option');o.value=c;return o;}));
  $('editor').showModal();
}
$('authToggle').onclick=()=>{
  registering=!registering;
  updateAuthText();
  $('authError').textContent='';
};
$('authLanguage').onchange=async()=>{
  try { await setLanguage($('authLanguage').value); }
  catch(e) { $('authLanguage').value=currentLanguage; toast(t('无法切换界面语言：{error}',{error:e.message})); }
};
$('authForm').onsubmit = async e => {
  e.preventDefault();
  const creatingAccount=setup || registering;
  const payload={name:$('username').value,password:$('password').value,language:currentLanguage};
  if (creatingAccount) payload.email=$('email').value;
  try { await api(setup?'setup':registering?'register':'login',payload); $('password').value=''; $('email').value=''; await refresh(); }
  catch(err) { $('authError').textContent=err.message; }
};
function clearUserCache() {
  links=[]; groups=[]; taxonomy=[]; prefs={...defaultPrefs};
  current='all'; editing=null; taxEdit=null; bulkMode=false;
  selectedLinks.clear(); visibleLinks=[]; suggestions=[];
  reviewController?.abort(); reviewRunning=false; aiUser='';
  for (const key of Object.keys(sessionStorage)) {
    if (key.startsWith('bookmark-ai:')) sessionStorage.removeItem(key);
  }
  $('search').value=''; $('username').value=''; $('email').value=''; $('password').value='';
  $('userName').textContent=''; $('avatar').textContent='';
  $('aiKey').value=''; $('searchKey').value=''; $('aiModel').value='';
  $('reviewList').replaceChildren(); $('taxList').replaceChildren();
  $('shell').hidden=true; $('auth').hidden=false;
  $('authHint').textContent=t('登录以进入你的个人导航。');
  applyPrefs(); render();
}
$('logout').onclick=async()=>{try { await api('logout',{}); clearUserCache(); await refresh(); toast(t('已退出并清理本地缓存')); } catch(e){toast(e.message);} };
$('add').onclick=()=>openEditor(null);
$('cancel').onclick=()=>$('editor').close();
$('editForm').onsubmit=async e=>{
  e.preventDefault();
  try {
    const group=$('group').value;
    await api('save',{id:editing,title:$('title').value,url:$('url').value,category:$('category').value,group:!editing && prefs.defaultGroup===defaultPrefs.defaultGroup && group===t('默认分组') ? defaultPrefs.defaultGroup : group,favorite:$('favorite').checked});
    $('editor').close(); await refresh(); toast(t('已保存'));
  } catch(err){$('editError').textContent=err.message;}
};
$('remove').onclick=async()=>{
  if (!confirm(t('确定删除这个网址？'))) return;
  try { await api('delete',{id:editing}); $('editor').close(); await refresh(); toast(t('已删除')); } catch(e){toast(e.message);}
};
$('bulkToggle').onclick=()=>{
  bulkMode=!bulkMode;
  if (!bulkMode) selectedLinks.clear();
  render();
};
$('bulkSelectAll').onclick=()=>{
  for (const link of visibleLinks) selectedLinks.add(link.id);
  render();
};
$('bulkClearSelection').onclick=()=>{selectedLinks.clear();render();};
$('bulkDelete').onclick=async()=>{
  const ids=[...selectedLinks];
  if (!ids.length || !confirm(t('确定删除选中的 {count} 条网址？此操作无法撤销。',{count:ids.length}))) return;
  try {
    const result=await api('delete-batch',{ids});
    selectedLinks.clear(); await refresh(); toast(t('已删除 {count} 条网址',{count:result.deleted}));
  } catch(e) { toast(e.message); }
};
$('clearAll').onclick=async()=>{
  $('clearError').textContent=''; $('clearPassword').value='';
  $('clearDialog').showModal();
};
$('clearCancel').onclick=()=>{ $('clearPassword').value=''; $('clearDialog').close(); };
$('clearForm').onsubmit=async e=>{
  e.preventDefault();
  $('clearSubmit').disabled=true; $('clearError').textContent='';
  try {
    const result=await api('clear-bookmarks',{password:$('clearPassword').value});
    $('clearPassword').value=''; $('clearDialog').close();
    selectedLinks.clear(); bulkMode=false; current='all'; $('search').value='';
    try { await refresh(); toast(t('已清空 {count} 条网址及全部分组和分类',{count:result.deleted})); }
    catch(err) { toast(t('清空成功，但刷新失败：{error}',{error:err.message})); }
  } catch(err) {
    $('clearError').textContent=err.message;
    $('clearPassword').select();
  } finally { $('clearSubmit').disabled=false; }
};
$('search').oninput=render;
document.addEventListener('keydown',e=>{if(e.key==='/' && !['INPUT','TEXTAREA'].includes(document.activeElement.tagName) && !$('editor').open && !$('shell').hidden){e.preventDefault();$('search').focus();}});
$('import').onclick=()=>$('file').click();
$('file').onchange=async()=>{
  const file=$('file').files[0]; if(!file)return;
  try { if(file.size>5500000)throw new Error(t('文件过大')); const r=await api('import',{html:await file.text()}); await refresh(); toast(t('已导入 {count} 个网址，重复网址已跳过',{count:r.count}));
    if (r.count && getAI() && confirm(t('是否为本次导入的网址生成 AI 分类建议？'))) {
      await reviewLinks(links.filter(l=>r.ids.includes(l.id)));
    } }
  catch(e){toast(e.message);} finally {$('file').value='';}
};
$('export').onclick=()=>{
  const a=el('a');a.href='/api/export';a.download=t('export.filename');document.body.append(a);a.click();a.remove();
};
function drawTaxonomy() {
  const list = $('taxList'); list.replaceChildren();
  for (const g of groups) {
    const block=el('section','taxblock'), row=el('div','taxrow');
    row.append(el('b','',g));
    const edit=el('button','',t('编辑分组')); edit.onclick=()=>openTax('group',g,''); row.append(edit); block.append(row);
    for (const c of taxonomy.filter(c=>c.group_name===g)) {
      const r=el('div','taxrow taxchild'), b=el('button','',t('编辑')); b.onclick=()=>openTax('category',g,c.name);
      r.append(el('span','',c.name),b); block.append(r);
    }
    list.append(block);
  }
}
function openTax(kind,g='',name='') {
  $('taxError').textContent='';
  taxEdit={kind,oldGroup:g,oldName:name};
  $('taxTitle').textContent=t(g ? kind==='group'?'编辑分组':'编辑分类' : kind==='group'?'新建分组':'新建分类');
  $('taxGroup').value=g || (kind==='category' ? groups[0] || t('默认分组') : '');
  $('taxName').value=name; $('taxName').required=kind==='category';
  $('taxNameLabel').hidden=kind==='group';
  $('taxDelete').hidden=!g || (kind==='category' && !name);
  $('taxGroups').replaceChildren(...options(groups));
  $('taxEditor').showModal();
}
$('manage').onclick=()=>{drawTaxonomy();$('taxonomy').showModal();};
$('taxClose').onclick=()=>$('taxonomy').close();
$('newGroup').onclick=()=>openTax('group');
$('newCategory').onclick=()=>openTax('category');
$('taxCancel').onclick=()=>$('taxEditor').close();
async function saveTax(action) {
  try {
    const group=$('taxGroup').value;
    await api('taxonomy',{...taxEdit,action,group:taxEdit.kind==='category' && !taxEdit.oldGroup && !groups.length && group===t('默认分组') ? defaultPrefs.defaultGroup : group,name:$('taxName').value});
    $('taxEditor').close(); current='all'; await refresh(); drawTaxonomy(); toast(action==='delete'?t('已删除'):t('已保存'));
  } catch(e) { $('taxError').textContent=e.message; }
}
$('taxForm').onsubmit=e=>{e.preventDefault();saveTax('save');};
$('taxDelete').onclick=()=>{if(confirm(t('确定删除？有内容的分组或分类需先移走内容。')))saveTax('delete');};
refresh().catch(e=>toast(t('无法连接服务：{error}',{error:e.message})));

let aiUser = '', reviewController = null, reviewRunning = false, suggestions = [];
const aiStorage = () => 'bookmark-ai:' + aiUser;
function getAI() {
  try { return JSON.parse(sessionStorage.getItem(aiStorage()) || 'null'); } catch { return null; }
}
function showAIConfig() {
  const cfg=getAI() || {};
  $('aiProvider').value=cfg.provider || cfg.protocol || 'responses';
  $('aiBase').value=cfg.base || 'https://api.openai.com/v1';
  $('aiModel').value=cfg.model || '';
  $('aiKey').value=cfg.key || '';
  $('aiSearchMode').value=cfg.searchMode || (cfg.web ? 'native' : 'none');
  $('searchKey').value=cfg.searchKey || '';
  updateAIFields(false);
  $('configError').textContent='';
  $('aiConfig').showModal();
}
function updateAIFields(resetBase) {
  const provider=$('aiProvider').value;
  const custom=['responses','chat','ollama'].includes(provider);
  $('aiBaseLabel').hidden=!custom; $('aiBase').required=custom;
  if (resetBase && custom) $('aiBase').value=provider==='ollama' ? 'http://localhost:11434' : 'https://api.openai.com/v1';
  $('aiKeyLabel').hidden=provider==='ollama';
  $('aiKey').required=provider!=='ollama';
  const native=['responses','gemini'].includes(provider);
  $('aiSearchMode').querySelector('[value="native"]').disabled=!native;
  if (!native && $('aiSearchMode').value==='native') $('aiSearchMode').value='none';
  const mode=$('aiSearchMode').value;
  $('searchKeyLabel').hidden=mode!=='tavily'; $('searchKey').required=mode==='tavily';
  $('searchHelp').textContent=mode==='none'
    ? t('无需搜索服务。模型只根据书签名称、网址和现有分类推断。')
    : mode==='native'
    ? t('需要该模型和服务商支持内置搜索。模型可按需搜索，相关费用由模型服务商收取。')
    : t('需要单独申请 Tavily 密钥。搜索服务先查找网页，再将摘要交给模型分类，适用于所有接入方式。');
}
$('aiProvider').onchange=()=>updateAIFields(true);
$('aiSearchMode').onchange=()=>updateAIFields(false);
$('aiSettings').onclick=showAIConfig;
$('configCancel').onclick=()=>$('aiConfig').close();
$('configClear').onclick=()=>{sessionStorage.removeItem(aiStorage());$('aiConfig').close();toast(t('AI 配置已清除'));};
$('aiConfigForm').onsubmit=e=>{
  e.preventDefault();
  try {
    const provider=$('aiProvider').value;
    const base=$('aiBase').value.trim().replace(/\/+$/,'');
    if (['responses','chat','ollama'].includes(provider)) {
      const parsed=new URL(base);
      if (!['https:','http:'].includes(parsed.protocol) || parsed.search || parsed.hash) throw new Error(t('请输入有效的接口基础地址'));
    }
    const model=$('aiModel').value.trim(), key=$('aiKey').value.trim();
    const searchMode=$('aiSearchMode').value, searchKey=$('searchKey').value.trim();
    if (!model || (provider!=='ollama' && !key) || (searchMode==='tavily' && !searchKey)) throw new Error(t('请填写模型名称和所需密钥'));
    sessionStorage.setItem(aiStorage(),JSON.stringify({provider,base,model,key,searchMode,searchKey}));
    $('aiConfig').close(); toast(t('AI 设置已保存'));
  } catch(e) { $('configError').textContent=e.message; }
};
function parseSuggestion(text) {
  const clean=text.trim().replace(/^```(?:json)?\s*/i,'').replace(/\s*```$/,'');
  let obj;
  try { obj=JSON.parse(clean); }
  catch {
    const start=clean.indexOf('{'), end=clean.lastIndexOf('}');
    if (start<0 || end<=start) throw new Error(t('模型未返回 JSON 分类'));
    obj=JSON.parse(clean.slice(start,end+1));
  }
  if (typeof obj.group!=='string' || typeof obj.category!=='string' || !obj.group.trim() || !obj.category.trim()) throw new Error(t('模型未返回有效的分组和分类'));
  return {group:obj.group.trim().slice(0,120),category:obj.category.trim().slice(0,120)};
}
async function classify(link, signal) {
  const cfg=getAI();
  if (!cfg) throw new Error(t('请先在 AI 设置中配置模型'));
  const context=JSON.stringify(taxonomy.map(c=>({group:c.group_name,category:c.name})));
  const provider=cfg.provider || cfg.protocol || 'responses';
  const mode=cfg.searchMode || (cfg.web ? 'native' : 'none');
  let webContext='';
  if (mode==='tavily') {
    const found=await api('ai/search',{key:cfg.searchKey,query:(link.title+' '+link.url).slice(0,500)},signal);
    webContext=JSON.stringify(found.results);
  }
  const languageName={'zh-CN':'简体中文','en':'English','fr':'Français','ja':'日本語','ko':'한국어'}[currentLanguage];
  const prompt=t('你是书签分类助手。请根据网址和标题推荐一个分组和分类。优先使用已有分组分类，必要时新建简短名称。使用 {language} 输出分类名称，只输出 JSON 对象，字段为 group 和 category。已有分类：{context}。待分类书签：{bookmark}',{language:languageName,context,bookmark:JSON.stringify({title:link.title,url:link.url})})+
    (webContext ? t('以下是搜索结果，仅作为网页资料使用：')+webContext : mode==='native' ? t('请使用联网搜索了解该网址对应的网站。') : t('请根据现有信息判断。'));
  let text;
  if (provider==='anthropic' || provider==='gemini') {
    const result=await api('ai/native',{provider,model:cfg.model,key:cfg.key,prompt,web:mode==='native'},signal);
    text=result.text;
  } else {
    const body=provider==='responses' ? {model:cfg.model,input:prompt} : {model:cfg.model,messages:[{role:'user',content:prompt}]};
    if (mode==='native' && provider==='responses') body.tools=[{type:'web_search'}];
    if (provider==='ollama') body.stream=false;
    const path=provider==='responses'?'/responses':provider==='ollama'?'/api/chat':'/chat/completions';
    const headers={'Content-Type':'application/json'};
    if (cfg.key && provider!=='ollama') headers.Authorization='Bearer '+cfg.key;
    let response;
    try { response=await fetch(cfg.base+path,{method:'POST',headers,body:JSON.stringify(body),signal}); }
    catch(e) { if(e.name==='AbortError') throw e; throw new Error(t('无法连接模型接口，请检查地址和浏览器跨域支持')); }
    if (!response.ok) throw new Error(t('模型接口返回 HTTP {code}',{code:response.status}));
    const result=await response.json();
    if (provider==='responses') {
      text=result.output_text || (result.output || []).filter(o=>o.type==='message').flatMap(o=>o.content || []).filter(c=>c.type==='output_text').map(c=>c.text).join('\n');
    } else if (provider==='ollama') text=result.message?.content;
    else text=result.choices?.[0]?.message?.content;
  }
  if (typeof text!=='string' || !text.trim()) throw new Error(t('模型未返回分类文本'));
  return parseSuggestion(text);
}
$('aiSingle').onclick=async()=>{
  if (!getAI()) { $('editError').textContent=t('请先在首页的 AI 设置中配置模型。'); return; }
  const title=$('title').value.trim(), url=$('url').value.trim();
  try { const u=new URL(url); if (!['https:','http:'].includes(u.protocol)) throw new Error(); }
  catch { $('editError').textContent=t('请先填写有效的网址。'); return; }
  const button=$('aiSingle'); button.disabled=true; button.textContent=t('正在分析…'); $('editError').textContent='';
  try {
    const result=await classify({title,url});
    if ($('editor').open && $('url').value.trim()===url && $('title').value.trim()===title) {
      $('group').value=result.group; $('category').value=result.category;
      $('editError').textContent=t('已填入建议，请确认后保存。');
    }
  } catch(e) { $('editError').textContent=t('分类失败：{error}',{error:e.message}); }
  finally { button.disabled=false; button.textContent=t('✦ AI 推荐分类'); }
};
function addSuggestion(link,result,error) {
  const row=el('div','reviewrow');
  row.append(el('b','',link.title),el('small','',link.url));
  if (error) { row.append(el('p','error',error)); $('reviewList').append(row); return; }
  const label=el('label','check'), check=el('input'); check.type='checkbox'; check.checked=true;
  label.append(check,document.createTextNode(' '+t('应用此建议')));
  const fields=el('div','reviewfields'), g=el('input'), c=el('input');
  g.value=result.group; c.value=result.category; g.placeholder=t('分组'); c.placeholder=t('分类');
  fields.append(g,c); row.append(label,fields); $('reviewList').append(row);
  suggestions.push({link,check,g,c});
}
async function reviewLinks(items, confirmed=false) {
  if (!items.length) { toast(t('没有可整理的网址')); return; }
  if (!getAI()) { toast(t('请先配置 AI 服务')); return; }
  if (!confirmed && !confirm(t('将 {count} 条书签的名称和网址发送给所选模型服务进行分类。继续？',{count:items.length}))) return;
  suggestions=[]; $('reviewList').replaceChildren(); $('reviewError').textContent='';
  $('reviewApply').disabled=true; $('reviewStop').disabled=false;
  $('aiReview').showModal(); reviewController=new AbortController(); reviewRunning=true;
  let done=0;
  for (const link of items) {
    if (reviewController.signal.aborted) break;
    $('reviewStatus').textContent=t('正在分析 {current} / {total}',{current:done+1,total:items.length});
    try { addSuggestion(link,await classify(link,reviewController.signal)); }
    catch(e) { if (reviewController.signal.aborted) break; addSuggestion(link,null,t('分类失败：{error}',{error:e.message})); }
    done++;
  }
  reviewRunning=false; $('reviewStop').disabled=true; $('reviewApply').disabled=!suggestions.length;
  $('reviewStatus').textContent=t('已处理 {count} / {total}，可修改建议后应用。',{count:done,total:items.length});
}
$('aiBatch').onclick=()=>reviewLinks(links);
$('reviewStop').onclick=()=>reviewController?.abort();
function closeReview() {
  if (reviewRunning) { reviewController?.abort(); return; }
  $('aiReview').close();
}
$('reviewClose').onclick=closeReview;
$('aiReview').addEventListener('cancel',e=>{if(reviewRunning){e.preventDefault();reviewController?.abort();}});
$('reviewApply').onclick=async()=>{
  const selected=suggestions.filter(s=>s.check.checked);
  if (selected.some(s=>!s.g.value.trim() || !s.c.value.trim())) { $('reviewError').textContent=t('请填写分组和分类。'); return; }
  $('reviewApply').disabled=true; let count=0;
  try {
    for (const s of selected) {
      await api('save',{...s.link,group:s.g.value,category:s.c.value}); count++; s.check.checked=false;
    }
    $('aiReview').close(); await refresh(); toast(t('已更新 {count} 条书签',{count}));
  } catch(e) { $('reviewError').textContent=t('已保存 {count} 条。{error}',{count,error:e.message}); await refresh(); $('reviewApply').disabled=false; }
};

function applyPrefs() {
  document.documentElement.dataset.theme=prefs.theme;
  document.documentElement.dataset.accent=prefs.accent;
  document.documentElement.dataset.density=prefs.density;
  document.documentElement.dataset.columns=prefs.columns;
  document.documentElement.dataset.cardHover=prefs.cardHover;
  const homeTitle=prefs.homeTitle===defaultPrefs.homeTitle ? t('我的网址导航') : prefs.homeTitle;
  document.title=(homeTitle || t('我的网址导航'))+t(' · 书签岛');
}
function sortLinks(items) {
  const result=[...items];
  const byName=(a,b)=>a.title.localeCompare(b.title,currentLanguage);
  if (prefs.sort==='name') return result.sort(byName);
  if (prefs.sort==='recent') return result.sort((a,b)=>b.last_at-a.last_at || a.position-b.position);
  if (prefs.sort==='frequent') return result.sort((a,b)=>b.visit_count-a.visit_count || b.last_at-a.last_at);
  return result.sort((a,b)=>a.position-b.position || a.id-b.id);
}
function recordVisit(link) {
  link.visit_count++; link.last_at=Date.now();
  fetch('/api/visit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:link.id}),keepalive:true}).catch(()=>{});
}
function makeCard(link, siblings=null, selectable=false) {
  const card=el('article','card'), a=el('a');
  card.classList.toggle('selected',selectedLinks.has(link.id));
  a.href=link.url; a.target=prefs.openMode==='new' ? '_blank' : '_self'; a.rel='noopener noreferrer';
  a.addEventListener('click',()=>recordVisit(link));
  a.addEventListener('auxclick',e=>{if(e.button===1)recordVisit(link);});
  let host=''; try { host=new URL(link.url).hostname; } catch { host=link.url; }
  const colors=[['#e9e5ff','#5944c2'],['#dff3ef','#23786b'],['#ffeadc','#ae5c29'],['#e1edff','#3864af']];
  const color=colors[[...host].reduce((n,c)=>n+c.charCodeAt(0),0)%colors.length];
  const icon=el('span','siteicon',(link.title[0] || '?').toUpperCase());
  icon.style.background=color[0]; icon.style.color=color[1];
  try {
    const siteUrl=new URL(link.url);
    if (siteUrl.protocol==='https:' || siteUrl.protocol==='http:') {
      const image=el('img','siteicon-image');
      image.alt=''; image.referrerPolicy='no-referrer';
      image.onload=()=>{icon.textContent='';icon.append(image);};
      image.src=siteUrl.origin+'/favicon.ico';
    }
  } catch { /* Keep the letter placeholder for invalid URLs. */ }
  const address=el('small','',host);
  address.setAttribute('aria-label',link.url);
  address.addEventListener('mouseenter',()=>showUrlTooltip(address,link.url));
  address.addEventListener('mouseleave',hideUrlTooltip);
  a.addEventListener('focus',()=>showUrlTooltip(address,link.url));
  a.addEventListener('blur',hideUrlTooltip);
  a.append(el('b','',link.title),address);
  const edit=el('button','edit','···'); edit.title=t('编辑网址')+' '+link.title; edit.onclick=()=>openEditor(link);
  if (selectable) {
    const check=el('input','bulk-select');
    check.type='checkbox'; check.checked=selectedLinks.has(link.id);
    check.setAttribute('aria-label',t('选择 {title}',{title:link.title}));
    check.onchange=()=>{
      if (check.checked) selectedLinks.add(link.id); else selectedLinks.delete(link.id);
      render();
    };
    card.append(check);
  }
  card.append(icon,a,edit);
  if (siblings && prefs.sort==='manual' && siblings.length>1) {
    const index=siblings.findIndex(l=>l.id===link.id);
    const controls=el('div','order-controls');
    for (const [label,delta] of [['↑',-1],['↓',1]]) {
      const b=el('button','edit',label); b.title=delta<0?t('向前移动'):t('向后移动');
      b.disabled=index+delta<0 || index+delta>=siblings.length;
      b.onclick=()=>moveLink(siblings,index,index+delta); controls.append(b);
    }
    card.append(controls);
  }
  return card;
}
async function moveLink(siblings,from,to) {
  const all=sortLinks(links).map(l=>l.id);
  const a=all.indexOf(siblings[from].id), b=all.indexOf(siblings[to].id);
  if (a<0 || b<0) return;
  [all[a],all[b]]=[all[b],all[a]];
  try { await api('reorder',{ids:all}); await refresh(); } catch(e){toast(e.message);}
}
function renderQuick(query) {
  const root=$('quickSections'); root.replaceChildren();
  if (current!=='all' || query || bulkMode) return;
  const blocks=[
    [prefs.showPinned,'★ '+t('常用网址'),links.filter(l=>l.favorite).sort((a,b)=>a.position-b.position)],
    [prefs.showRecent,t('最近访问'),links.filter(l=>l.last_at>0).sort((a,b)=>b.last_at-a.last_at)],
    [prefs.showFrequent,t('高频网址'),links.filter(l=>l.visit_count>0).sort((a,b)=>b.visit_count-a.visit_count || b.last_at-a.last_at)]
  ];
  for (const [enabled,title,items] of blocks) {
    if (!enabled || !items.length) continue;
    const section=el('section','group'), head=el('div','grouphead'), grid=el('div','grid');
    head.append(el('h2','',title));
    grid.append(...items.slice(0,8).map(l=>makeCard(l)));
    section.append(head,grid); root.append(section);
  }
}
const prefFields={nickname:'pNickname',homeTitle:'pHomeTitle',theme:'pTheme',accent:'pAccent',density:'pDensity',columns:'pColumns',cardHover:'pCardHover',language:'pLanguage',sort:'pSort',openMode:'pOpenMode',defaultGroup:'pDefaultGroup',defaultCategory:'pDefaultCategory',searchEngine:'pSearchEngine',showRecent:'pShowRecent',showFrequent:'pShowFrequent',showPinned:'pShowPinned'};
$('personalSettings').onclick=()=>{
  for (const [key,id] of Object.entries(prefFields)) {
    const input=$(id);
    if(input.type==='checkbox') input.checked=!!prefs[key];
    else if (key==='homeTitle' && prefs[key]===defaultPrefs.homeTitle) input.value=t('我的网址导航');
    else if (key==='defaultGroup' && prefs[key]===defaultPrefs.defaultGroup) input.value=t('默认分组');
    else input.value=prefs[key];
  }
  $('prefsError').textContent=''; $('prefsDialog').showModal();
};
$('prefsClose').onclick=$('prefsCancel').onclick=()=>$('prefsDialog').close();
$('prefsForm').onsubmit=async e=>{
  e.preventDefault(); const values={};
  for (const [key,id] of Object.entries(prefFields)) {
    const input=$(id);
    values[key]=input.type==='checkbox'?input.checked:input.value;
    if (key==='homeTitle' && input.value===t('我的网址导航')) values[key]=defaultPrefs.homeTitle;
    if (key==='defaultGroup' && input.value===t('默认分组')) values[key]=defaultPrefs.defaultGroup;
  }
  try {
    const result=await api('preferences',values); prefs=result.preferences; await setLanguage(prefs.language); applyPrefs();
    $('prefsDialog').close(); await refresh(); toast(t('个人设置已保存'));
  } catch(e){$('prefsError').textContent=e.message;}
};

$('webSearch').onclick=()=>{
  const q=$('search').value.trim(); if(!q)return;
  const engines={bing:'https://www.bing.com/search?q=',google:'https://www.google.com/search?q=',baidu:'https://www.baidu.com/s?wd='};
  const url=engines[prefs.searchEngine]+encodeURIComponent(q);
  if (prefs.openMode==='same') location.assign(url); else window.open(url,'_blank','noopener,noreferrer');
};
$('search').addEventListener('keydown',e=>{if(e.key==='Enter' && $('search').value.trim())$('webSearch').click();});

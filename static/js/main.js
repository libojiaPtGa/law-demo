/* ============================================================================
 * 律衡 · 法律知识库问答 —— 前端入口
 *
 * 结构分为两层：
 *   1) 接口层 api —— axios 单实例 + 按资源分组的请求函数；
 *   2) 应用层    —— Vue 应用（视图状态 + 交互逻辑）。
 *
 * 约定：
 *   - 页面文本一律用 {{ }} 插值渲染，不使用 v-html，杜绝 XSS；
 *   - 所有接口以 /api 为前缀，token 由请求拦截器统一携带；
 *   - 视图切换：opening → login → home(四入口) / rag / chat / docs / nav。
 * ========================================================================= */

const createApp = window.Vue.createApp;

/* ---------------------------------------------------------------------------
 * 一、接口层
 * ------------------------------------------------------------------------- */

const TOKEN_KEY = 'lawrag_token';

// axios 单实例：统一 base URL、超时、鉴权头
const http = axios.create({ baseURL: '/api', timeout: 120000 });

http.interceptors.request.use((config) => {
  const token = sessionStorage.getItem(TOKEN_KEY);
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// 从后端统一错误体 {"code":..., "message": "..."} 中提取可读信息
const errText = (err) => {
  const body = (err.response && err.response.data) || {};
  if (typeof body === 'string') return body;
  return body.message || body.detail || err.message || '网络异常，请检查服务是否启动';
};

// 按资源分组的接口封装，页面代码只调用这里，不直接写 URL
const api = {
  // 认证
  login: (username, password) => http.post('/auth/login', { username, password }),
  me: () => http.get('/auth/me'),

  // 统计与模型设置
  stats: () => http.get('/stats'),
  settings: () => http.get('/settings'),
  switchProvider: (provider) => http.put('/settings', { provider }),
  testProvider: (provider) => http.post('/settings/test', { provider }),

  // 知识库管理
  upload: (form) => http.post('/content/upload', form, { timeout: 240000 }),
  addText: (title, text) => http.post('/content/text', { title, text }),
  reindex: () => http.post('/content/reindex', null, { timeout: 300000 }),
  documents: () => http.get('/content'),
  document: (id) => http.get(`/content/${id}`),
  deleteDocument: (id) => http.delete(`/content/${id}`),
  downloadDocument: (id) => http.get(`/content/${id}/file`, { responseType: 'blob' }),

  // 问答与审计
  chat: (question) => http.post('/chat', { question }, { timeout: 240000 }),
  securityEvents: () => http.get('/security/events'),
};

// 统一响应格式拆封：{"code":0,"message":"ok","data":...} → 直接返回 data
// 文件下载是二进制流，原样返回；成功响应里的非 0 code 视为业务失败。
http.interceptors.response.use((res) => {
  if (res.config && res.config.responseType === 'blob') return res.data;
  const body = res.data;
  if (body && typeof body === 'object' && typeof body.code === 'number') {
    if (body.code === 0) return body.data;
    const err = new Error(body.message || '请求失败');
    err.response = res;
    throw err;
  }
  return body;
}, (err) => {
  // 401 统一退回登录页（登录接口本身除外）
  if (vm && err.response && err.response.status === 401 && !err.config.url.startsWith('/auth/login')) {
    vm.forceLogout();
  }
  return Promise.reject(err);
});

/* ---------------------------------------------------------------------------
 * 二、应用层
 * ------------------------------------------------------------------------- */

const app = createApp({
  data() {
    return {
      // —— 视图与登录 ——
      view: 'opening',
      scrollY: 0,
      loginForm: { username: '', password: '' },
      loginError: '',
      loginErrorTick: 0,
      loginBusy: false,
      username: '',

      // —— 侧边栏导航 ——
      navItems: [
        { id: 'home', label: '概览' },
        { id: 'rag', label: 'RAG 管理' },
        { id: 'chat', label: '开始对话' },
        { id: 'docs', label: '已上传内容' },
        { id: 'nav', label: '法律导航' },
      ],

      // —— 主页统计 ——
      stats: { documents: 0, chunks: 0 },

      // —— 模型设置 ——
      settings: {
        provider: 'local',
        embed_provider: 'local',
        providers: [],
        active_embedder: '',
        foreign_chunks: 0,
        offline_fallback: true,
      },
      testResult: null,
      testing: false,
      reindexBusy: false,

      // —— 上传与粘贴 ——
      dragActive: false,
      uploads: [],
      pasteForm: { title: '', text: '' },
      pasteBusy: false,

      // —— 安全审计 ——
      audit: [],

      // —— 对话 ——
      messages: [],
      draft: '',
      chatBusy: false,
      suggestions: [
        '劳动合同约定试用期最长多久？',
        '民间借贷利率上限如何认定？',
        '正当防卫与互殴如何区分？',
        '诉讼时效一般是多少年，如何中断？',
      ],

      // —— 文档浏览 ——
      documents: [],
      detail: null,
      deleteArm: false,

      // —— 法律导航（全部为真实站点，跳转新窗口） ——
      navGroups: [
        {
          name: '权威法规与司法',
          links: [
            { name: '国家法律法规数据库', url: 'https://flk.npc.gov.cn', desc: '全国人大官方发布，法律、行政法规、地方性法规原文。' },
            { name: '中国裁判文书网', url: 'https://wenshu.court.gov.cn', desc: '最高人民法院主办，检索真实裁判文书与案例。' },
            { name: '最高人民法院', url: 'https://www.court.gov.cn', desc: '司法解释、指导性案例与司法政策。' },
            { name: '最高人民检察院', url: 'https://www.spp.gov.cn', desc: '检察业务、典型案例与公益诉讼。' },
          ],
        },
        {
          name: '公共法律服务',
          links: [
            { name: '中国法律服务网（12348）', url: 'https://12348.gov.cn', desc: '司法部公共法律服务平台，在线咨询与法律援助。' },
            { name: '中国普法网', url: 'http://legalinfo.moj.gov.cn', desc: '法治宣传、以案释法与普法资料。' },
            { name: '中华人民共和国司法部', url: 'https://www.moj.gov.cn', desc: '司法行政政策、律师与公证管理。' },
            { name: '信用中国', url: 'https://www.creditchina.gov.cn', desc: '失信被执行人、行政处罚等信用信息查询。' },
          ],
        },
        {
          name: '学术与书籍',
          links: [
            { name: '北大法宝', url: 'https://www.pkulaw.com', desc: '法律法规与司法案例专业数据库（部分需订阅）。' },
            { name: '中国知网 CNKI', url: 'https://www.cnki.net', desc: '法学论文与学术期刊检索。' },
            { name: '《民法典释义》黄薇 主编', url: 'https://search.douban.com/book/subject_search?search_text=' + encodeURIComponent('民法典释义 黄薇'), desc: '逐条释义，理解法条立法本意。' },
            { name: '《刑法学》张明楷', url: 'https://search.douban.com/book/subject_search?search_text=' + encodeURIComponent('刑法学 张明楷'), desc: '刑法体系化学习的经典教科书。' },
            { name: '《民法思维》王泽鉴', url: 'https://search.douban.com/book/subject_search?search_text=' + encodeURIComponent('民法思维 王泽鉴'), desc: '请求权基础方法，训练案例分析。' },
            { name: '《劳动合同法实务》', url: 'https://search.douban.com/book/subject_search?search_text=' + encodeURIComponent('劳动合同法实务'), desc: '劳动争议实务操作与案例解析。' },
          ],
        },
      ],

      toast: '',
    };
  },

  computed: {
    pageTitle() {
      const n = this.navItems.find((x) => x.id === this.view);
      return n ? n.label : '';
    },
    recentDocs() {
      return this.documents.slice(0, 6);
    },
    providerLabel() {
      const p = this.settings.providers.find((p) => p.id === this.settings.provider);
      return p ? p.name : this.settings.provider;
    },
  },

  watch: {
    view(v) {
      window.scrollTo(0, 0);
      if (v === 'home') { this.loadStats(); this.loadDocuments(); this.loadSettings(); }
      if (v === 'rag') { this.loadSettings(); this.loadAudit(); }
      if (v === 'docs') this.loadDocuments();
      if (v === 'chat') { this.scrollChat(); this.loadSettings(); }
    },
  },

  mounted() {
    vm = this;
    window.addEventListener('scroll', this.onScroll, { passive: true });
    // 已有 token 则跳过开场与登录，直接进入主界面
    if (sessionStorage.getItem(TOKEN_KEY)) {
      api.me()
        .then((res) => { this.username = res.username; this.view = 'home'; })
        .catch(() => sessionStorage.removeItem(TOKEN_KEY));
    }
  },

  methods: {
    /* —— 通用 —— */
    onScroll() { this.scrollY = window.scrollY; },
    parallax(factor) { return { transform: `translate3d(0, ${this.scrollY * factor}px, 0)` }; },
    go(view) { this.view = view; },
    host(url) { try { return new URL(url).host; } catch (e) { return url; } },
    fmtSize(bytes) {
      if (bytes < 1024) return bytes + ' B';
      if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
      return (bytes / 1024 / 1024).toFixed(2) + ' MB';
    },
    kindLabel(kind) {
      return { pdf: 'PDF', text: '文字', image: '图片', audio: '音频' }[kind] || '其他';
    },
    modeLabel(mode) {
      // 固定模式直接给中文标签；其余是通道 id（qwen/deepseek/local/cloud），映射成通道名
      const fixed = {
        offline: '离线检索', guard: '安全拦截', security: '安全拦截', empty: '知识库为空',
      };
      if (fixed[mode]) return fixed[mode];
      const p = this.settings.providers.find((x) => x.id === mode);
      return p ? p.name : mode;
    },
    eventLabel(name) {
      // 审计事件 → 中文展示名（未知事件保留原始英文字段便于排查）
      const map = {
        login_ok: '登录成功', login_fail: '登录失败', login_locked: '登录锁定',
        upload_ok: '上传入库', upload_rejected: '上传拦截', upload_injection: '上传注入拦截',
        text_ok: '文本入库', text_injection: '文本注入拦截',
        doc_delete: '删除文档', reindex: '重建索引',
        chat_ok: '法律问答', chat_refused: '越界拦截', chat_injection: '注入拦截',
        provider_switch: '切换通道', provider_test: '通道测试',
      };
      return map[name] || name;
    },
    showToast(message) { this.toast = message; setTimeout(() => { this.toast = ''; }, 2600); },

    /* —— 登录 —— */
    enter() { this.view = 'login'; },
    async doLogin() {
      if (!this.loginForm.username || !this.loginForm.password) {
        this.loginError = '请输入用户名和密码';
        this.loginErrorTick++;
        return;
      }
      this.loginBusy = true;
      try {
        const res = await api.login(this.loginForm.username, this.loginForm.password);
        sessionStorage.setItem(TOKEN_KEY, res.token);
        this.username = res.username;
        this.loginError = '';
        this.view = 'home';
      } catch (err) {
        this.loginError = errText(err);
        this.loginErrorTick++;
      } finally {
        this.loginBusy = false;
      }
    },
    logout() { this.resetSession(); this.view = 'opening'; },
    forceLogout() { this.resetSession(); this.view = 'login'; this.showToast('登录已过期，请重新登录'); },
    resetSession() {
      sessionStorage.removeItem(TOKEN_KEY);
      this.username = '';
      this.messages = [];
      this.documents = [];
      this.detail = null;
      this.audit = [];
      this.uploads = [];
      this.stats = { documents: 0, chunks: 0 };
    },

    /* —— 数据加载 —— */
    async loadStats() {
      try { this.stats = await api.stats(); } catch (err) { this.showToast(errText(err)); }
    },
    async loadSettings() {
      try { this.settings = await api.settings(); } catch (err) { this.showToast(errText(err)); }
    },
    async loadAudit() {
      try { this.audit = (await api.securityEvents()).events; } catch (err) { this.showToast(errText(err)); }
    },
    async loadDocuments() {
      try { this.documents = (await api.documents()).documents; } catch (err) { this.showToast(errText(err)); }
    },

    /* —— 模型设置 —— */
    providerName(id) {
      const p = this.settings.providers.find((p) => p.id === id);
      return p ? p.name : id;
    },
    async switchProvider(provider) {
      if (provider === this.settings.provider) return;
      try {
        this.settings = await api.switchProvider(provider);
        this.showToast('已切换到' + this.providerName(provider));
      } catch (err) { this.showToast(errText(err)); }
    },
    async testConnection() {
      this.testing = true;
      this.testResult = null;
      try {
        this.testResult = await api.testProvider(this.settings.provider);
      } catch (err) {
        this.testResult = { ok: false, detail: errText(err) };
      } finally {
        this.testing = false;
      }
    },
    async reindex() {
      this.reindexBusy = true;
      try {
        const res = await api.reindex();
        this.showToast(`已重建 ${res.reindexed} 个片段（${res.embedder}）`);
        await this.loadSettings();
      } catch (err) {
        this.showToast(errText(err));
      } finally {
        this.reindexBusy = false;
      }
    },

    /* —— 上传与粘贴 —— */
    onPick(event) {
      this.handleFiles(event.target.files);
      event.target.value = '';
    },
    onDrop(event) {
      this.dragActive = false;
      this.handleFiles(event.dataTransfer.files);
    },
    async handleFiles(files) {
      for (const file of Array.from(files).slice(0, 10)) {
        const entry = { id: Date.now() + file.name, name: file.name, status: 'uploading', info: '上传中…', warnings: [] };
        this.uploads.unshift(entry);
        const form = new FormData();
        form.append('file', file);
        try {
          const res = await api.upload(form);
          entry.status = 'ok';
          entry.info = `已入库 · ${res.chunks} 片段`;
          entry.warnings = res.warnings ? res.warnings.split('；') : [];
          if (res.degraded) this.showToast('模型通道不可用，已降级离线入库');
        } catch (err) {
          entry.status = 'error';
          entry.info = errText(err);
        }
      }
      this.loadStats();
      this.loadDocuments();
    },
    async submitPaste() {
      this.pasteBusy = true;
      try {
        const res = await api.addText(this.pasteForm.title, this.pasteForm.text);
        this.pasteForm.text = '';
        this.showToast(`已存入知识库 · ${res.chunks} 片段`);
        this.loadStats();
        this.loadDocuments();
      } catch (err) {
        this.showToast(errText(err));
      } finally {
        this.pasteBusy = false;
      }
    },

    /* —— 对话 —— */
    scrollChat() {
      this.$nextTick(() => {
        const el = this.$refs.chatBody;
        if (el) el.scrollTop = el.scrollHeight;
      });
    },
    async sendChat() {
      const question = this.draft.trim();
      if (!question || this.chatBusy) return;
      this.messages.push({ role: 'user', text: question, citations: [], guarded: false, mode: '' });
      this.draft = '';
      this.chatBusy = true;
      this.scrollChat();
      try {
        const res = await api.chat(question);
        this.messages.push({
          role: 'assistant',
          text: String(res.answer || '').replace(/\*\*(.+?)\*\*/g, '$1').replace(/^\s*#+\s*/gm, ''),
          citations: res.citations || [],
          guarded: !!res.guarded,
          mode: res.mode,
        });
      } catch (err) {
        this.messages.push({ role: 'assistant', text: errText(err), citations: [], guarded: true, mode: '' });
      } finally {
        this.chatBusy = false;
        this.scrollChat();
      }
    },

    /* —— 文档浏览 —— */
    async openDoc(id) {
      try {
        this.detail = await api.document(id);
        this.deleteArm = false;
      } catch (err) { this.showToast(errText(err)); }
    },
    async downloadDoc() {
      if (!this.detail) return;
      try {
        const blob = await api.downloadDocument(this.detail.id);
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = this.detail.orig_name || 'document';
        a.click();
        URL.revokeObjectURL(url);
      } catch (err) { this.showToast(errText(err)); }
    },
    async removeDoc() {
      if (!this.deleteArm) {
        this.deleteArm = true;
        setTimeout(() => { this.deleteArm = false; }, 4000);
        return;
      }
      try {
        await api.deleteDocument(this.detail.id);
        this.detail = null;
        this.deleteArm = false;
        this.showToast('已删除');
        this.loadStats();
        this.loadDocuments();
      } catch (err) { this.showToast(errText(err)); }
    },
  },
}).mount('#app');

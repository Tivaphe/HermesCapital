import { useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import {
  Activity, ArrowDownLeft, ArrowRight, ArrowUpRight, BarChart3, Bell, BookOpen,
  BriefcaseBusiness, Check, ChevronDown, ChevronLeft, CircleHelp, Clock3, Download,
  FileClock, Gauge, LayoutDashboard, LockKeyhole, Menu, MoreHorizontal, PieChart,
  RefreshCw, Search, Settings2, ShieldCheck, Sparkles, WalletCards, X, Zap,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';

type PageId = 'overview' | 'portfolio' | 'transactions' | 'allocation' | 'performance' | 'fund' | 'services';
type Envelope<T> = { data: T; meta?: { environment?: string; quality?: string; generated_at?: string; request_id?: string } };
type Fund = { fund_id: string; name?: string; fund_name?: string; base_currency?: string; mode?: string; status?: string };
type RecordValue = Record<string, unknown>;
type PortfolioSummary = RecordValue & { currency?: string; nav?: unknown; economic_result?: unknown; simple_return?: unknown; quality?: string; issues?: string[] };
type DashboardData = { fund?: Fund; summary?: PortfolioSummary; positions: RecordValue[]; transactions: RecordValue[]; allocations: RecordValue[]; valuations: RecordValue[]; serviceStatus?: RecordValue; environment?: string; generatedAt?: string };
type NavItem = { id: PageId; label: string; icon: LucideIcon; badge?: string };

const navigation: { label: string; items: NavItem[] }[] = [
  { label: 'GESTION', items: [
    { id: 'overview', label: 'Vue d’ensemble', icon: LayoutDashboard },
    { id: 'portfolio', label: 'Portefeuille', icon: BriefcaseBusiness },
    { id: 'transactions', label: 'Transactions', icon: FileClock },
    { id: 'allocation', label: 'Allocation', icon: PieChart },
    { id: 'performance', label: 'Performance', icon: BarChart3 },
  ] },
  { label: 'SYSTÈME', items: [
    { id: 'fund', label: 'Configuration du fonds', icon: Settings2 },
    { id: 'services', label: 'Santé des services', icon: Activity },
  ] },
];

const demoData: DashboardData = {
  fund: { fund_id: 'DEMO-FR-001', name: 'Fonds Horizon', base_currency: 'EUR', mode: 'PAPER', status: 'ACTIVE' },
  summary: {
    currency: 'EUR', nav: '128450.72', settled_cash: '18450.72', reserved_cash: '1250.00', available_cash: '17200.72',
    market_value: '110000.00', economic_result: '8450.72', simple_return: '0.0706', quality: 'SYNTHETIC_DEMO',
    accounting_revision: 248, valuation_as_of: '2026-12-21T09:45:00Z', issues: [],
  },
  positions: [
    { instrument_id: 'FR0000120271', listing_id: 'XPAR:AI', quantity_total: '42', quantity_available: '42', market_value_base: { amount: '61320.00', currency: 'EUR' }, market_price: { amount: '1460.00', currency: 'EUR' }, valuation_quality: 'SYNTHETIC', name: 'Air Liquide', symbol: 'AI.PA', change: 1.82, weight: 47.7 },
    { instrument_id: 'IE00B4L5Y983', listing_id: 'XLON:SWDA', quantity_total: '260', quantity_available: '260', market_value_base: { amount: '28470.00', currency: 'EUR' }, market_price: { amount: '109.50', currency: 'EUR' }, valuation_quality: 'SYNTHETIC', name: 'iShares Core MSCI World', symbol: 'SWDA', change: 0.64, weight: 22.2 },
    { instrument_id: 'US0378331005', listing_id: 'XNAS:AAPL', quantity_total: '85', quantity_available: '80', market_value_base: { amount: '14280.00', currency: 'EUR' }, market_price: { amount: '168.00', currency: 'EUR' }, valuation_quality: 'SYNTHETIC', name: 'Apple Inc.', symbol: 'AAPL', change: -0.34, weight: 11.1 },
    { instrument_id: 'FR0000120578', listing_id: 'XPAR:SAN', quantity_total: '150', quantity_available: '150', market_value_base: { amount: '8925.00', currency: 'EUR' }, market_price: { amount: '59.50', currency: 'EUR' }, valuation_quality: 'SYNTHETIC', name: 'Sanofi', symbol: 'SAN.PA', change: 0.91, weight: 7.0 },
    { instrument_id: 'US5949181045', listing_id: 'XNAS:MSFT', quantity_total: '18', quantity_available: '18', market_value_base: { amount: '7005.00', currency: 'EUR' }, market_price: { amount: '389.17', currency: 'EUR' }, valuation_quality: 'SYNTHETIC', name: 'Microsoft Corp.', symbol: 'MSFT', change: 0.28, weight: 5.5 },
  ],
  transactions: [
    { transaction_id: 'TX-26012', occurred_at: '2026-12-21T09:42:00Z', description: 'Achat · Air Liquide', instrument_id: 'FR0000120271', side: 'BUY', quantity: '2', amount: { amount: '2920.00', currency: 'EUR' }, status: 'BOOKED' },
    { transaction_id: 'TX-26011', occurred_at: '2026-12-20T15:18:00Z', description: 'Dividende · Sanofi', instrument_id: 'FR0000120578', side: 'INCOME', quantity: '—', amount: { amount: '78.00', currency: 'EUR' }, status: 'SETTLED' },
    { transaction_id: 'TX-26010', occurred_at: '2026-12-19T11:05:00Z', description: 'Achat · Apple Inc.', instrument_id: 'US0378331005', side: 'BUY', quantity: '5', amount: { amount: '840.00', currency: 'EUR' }, status: 'BOOKED' },
    { transaction_id: 'TX-26009', occurred_at: '2026-12-18T14:31:00Z', description: 'Frais de courtage', instrument_id: '—', side: 'FEE', quantity: '—', amount: { amount: '2.50', currency: 'EUR' }, status: 'BOOKED' },
    { transaction_id: 'TX-26008', occurred_at: '2026-12-17T10:12:00Z', description: 'Achat · iShares MSCI World', instrument_id: 'IE00B4L5Y983', side: 'BUY', quantity: '10', amount: { amount: '1095.00', currency: 'EUR' }, status: 'BOOKED' },
  ],
  valuations: [],
  allocations: [
    { label: 'Actions européennes', amount: '70100.00', weight: 54.6, color: 'mint' },
    { label: 'Actions américaines', amount: '21285.00', weight: 16.6, color: 'violet' },
    { label: 'ETF monde', amount: '19065.00', weight: 14.8, color: 'blue' },
    { label: 'Liquidités', amount: '18000.72', weight: 14.0, color: 'amber' },
  ],
  serviceStatus: { status: 'DEMO', database_ready: true, network_enabled: false, real_trading_enabled: false },
  environment: 'DEMO SYNTHÉTIQUE', generatedAt: '2026-12-21T09:45:00Z',
};

function asRecord(value: unknown): RecordValue { return value && typeof value === 'object' && !Array.isArray(value) ? value as RecordValue : {}; }
function asArray(value: unknown): RecordValue[] { return Array.isArray(value) ? value.map(asRecord) : []; }
function text(value: unknown, fallback = '—'): string { return typeof value === 'string' || typeof value === 'number' ? String(value) : fallback; }
function numeric(value: unknown): number | null {
  const raw = typeof value === 'object' && value !== null ? (value as RecordValue).amount : value;
  if (typeof raw !== 'number' && typeof raw !== 'string') return null;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : null;
}
function money(value: unknown, currency = 'EUR'): string {
  const resolvedCurrency = text(asRecord(value).currency, currency);
  const amount = numeric(value);
  if (amount === null) return 'Indisponible';
  return new Intl.NumberFormat('fr-FR', { style: 'currency', currency: resolvedCurrency, maximumFractionDigits: 2 }).format(amount);
}
function percent(value: unknown, alreadyPercent = false): string {
  const number = numeric(value);
  if (number === null) return '—';
  return new Intl.NumberFormat('fr-FR', { style: 'percent', signDisplay: 'exceptZero', maximumFractionDigits: 2 }).format(alreadyPercent ? number / 100 : number);
}
function dateTime(value: unknown): string {
  if (typeof value !== 'string') return '—';
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium', timeStyle: 'short' }).format(parsed);
}
async function getApi<T>(path: string, token: string): Promise<Envelope<T>> {
  const response = await fetch(path, { headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' } });
  const body = await response.json().catch(() => ({})) as RecordValue;
  if (!response.ok) {
    const detail = text(body.detail, text(body.title, `Réponse HTTP ${response.status}`));
    throw new Error(`${detail}${body.request_id ? ` · Réf. ${text(body.request_id)}` : ''}`);
  }
  return body as unknown as Envelope<T>;
}

function loadPageData(data: DashboardData, fund?: Fund): DashboardData {
  return { ...data, fund: fund ?? data.fund };
}

function BrandMark() {
  return <div className="brand-lockup"><div className="brand-mark"><span /><span /><span /><span /></div><div><strong>hermes<span>capital</span></strong><small>INVESTMENT LAB</small></div></div>;
}

function App() {
  const [page, setPage] = useState<PageId>('overview');
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [apiModal, setApiModal] = useState(false);
  const [apiToken, setApiToken] = useState(() => sessionStorage.getItem('hc.api.token') ?? '');
  const [connection, setConnection] = useState<'demo' | 'connecting' | 'connected' | 'error'>('demo');
  const [liveData, setLiveData] = useState<DashboardData | null>(null);
  const [error, setError] = useState('');
  const [fundId, setFundId] = useState('');
  const [lastRefresh, setLastRefresh] = useState(new Date());
  const [query, setQuery] = useState('');
  const data = liveData && connection !== 'demo' && connection !== 'error' ? liveData : demoData;
  const activeTitle = navigation.flatMap((group) => group.items).find((item) => item.id === page)?.label ?? 'Vue d’ensemble';
  const fundName = text(data.fund?.name ?? data.fund?.fund_name, 'Fonds de démonstration');
  const isLive = Boolean(liveData) && connection !== 'demo' && connection !== 'error';

  useEffect(() => {
    const handleNavigate = (event: Event) => {
      const target = (event as CustomEvent<PageId>).detail;
      if (target) navigate(target);
    };
    window.addEventListener('hc:navigate', handleNavigate);
    return () => window.removeEventListener('hc:navigate', handleNavigate);
  }, []);

  useEffect(() => {
    if (!mobileOpen) return;
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setMobileOpen(false); };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [mobileOpen]);

  async function connectApi(event?: FormEvent) {
    event?.preventDefault();
    const token = apiToken.trim();
    if (!token) { setError('Ajoutez le bearer local fourni par l’administrateur Hermes.'); return; }
    setConnection('connecting');
    setError('');
    sessionStorage.removeItem('hc.api.token');
    try {
      const fundResponse = await getApi<unknown[]>('/api/v1/funds', token);
      const funds = Array.isArray(fundResponse.data) ? fundResponse.data.map(asRecord) : [];
      if (funds.length === 0) throw new Error('Aucun fonds accessible avec ce principal. Vérifiez ses scopes côté serveur.');
      const selected = funds.find((item) => text(item.fund_id) === fundId) ?? funds[0];
      const selectedId = text(selected.fund_id);
      const fund: Fund = {
        fund_id: selectedId,
        name: text(selected.name ?? selected.fund_name, 'Fonds autorisé'),
        fund_name: text(selected.name ?? selected.fund_name, 'Fonds autorisé'),
        base_currency: text(selected.base_currency, 'EUR'),
        mode: text(selected.mode, 'PAPER'),
        status: text(selected.status, 'ACTIVE'),
      };
      const [summaryResult, positionsResult, transactionsResult, allocationsResult, valuationsResult, serviceResult] = await Promise.allSettled([
        getApi<unknown>(`/api/v1/funds/${encodeURIComponent(selectedId)}/portfolio/summary`, token),
        getApi<unknown[]>(`/api/v1/funds/${encodeURIComponent(selectedId)}/portfolio/positions`, token),
        getApi<unknown[]>(`/api/v1/funds/${encodeURIComponent(selectedId)}/transactions?page_size=8`, token),
        getApi<unknown>(`/api/v1/funds/${encodeURIComponent(selectedId)}/portfolio/allocations`, token),
        getApi<unknown[]>(`/api/v1/funds/${encodeURIComponent(selectedId)}/valuations?limit=50`, token),
        getApi<unknown>('/api/v1/system/status', token),
      ]);
      const summary = summaryResult.status === 'fulfilled' ? asRecord(summaryResult.value.data) as PortfolioSummary : undefined;
      const positions = positionsResult.status === 'fulfilled' ? asArray(positionsResult.value.data) : [];
      const transactions = transactionsResult.status === 'fulfilled' ? asArray(transactionsResult.value.data) : [];
      const allocationData = allocationsResult.status === 'fulfilled' ? allocationsResult.value.data : [];
      const allocationRecord = asRecord(allocationData);
      const allocations = Array.isArray(allocationData) ? asArray(allocationData) : asArray(allocationRecord.lines ?? allocationRecord.allocations);
      const valuations = valuationsResult.status === 'fulfilled' ? asArray(valuationsResult.value.data) : [];
      const serviceStatus = serviceResult.status === 'fulfilled' ? asRecord(serviceResult.value.data) : undefined;
      const generatedAt = summaryResult.status === 'fulfilled' ? summaryResult.value.meta?.generated_at : undefined;
      const environment = summaryResult.status === 'fulfilled' ? summaryResult.value.meta?.environment : undefined;
      const nextData = loadPageData({ summary, positions, transactions, allocations, valuations, serviceStatus, environment, generatedAt }, fund);
      sessionStorage.setItem('hc.api.token', token);
      setApiToken(token);
      setFundId(selectedId);
      setLiveData(nextData);
      setConnection('connected');
      setLastRefresh(new Date());
      setApiModal(false);
      const unavailable = [
        { label: 'résumé', result: summaryResult }, { label: 'positions', result: positionsResult },
        { label: 'transactions', result: transactionsResult }, { label: 'allocation', result: allocationsResult },
        { label: 'historique M05', result: valuationsResult }, { label: 'état système', result: serviceResult },
      ].filter((entry) => entry.result.status === 'rejected').map((entry) => entry.label);
      setError(unavailable.length ? `Connexion établie, mais ces lectures sont indisponibles : ${unavailable.join(', ')}. Les blocs restent vides, sans données de démonstration.` : '');
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : 'Connexion impossible.';
      setError(message);
      setConnection('error');
    }
  }

  function disconnectApi() {
    sessionStorage.removeItem('hc.api.token');
    setApiToken('');
    setLiveData(null);
    setConnection('demo');
    setError('');
    setApiModal(false);
  }

  async function refresh() {
    if (!apiToken || connection !== 'connected') { setLastRefresh(new Date()); return; }
    setConnection('connecting');
    await connectApi();
  }

  const filteredPositions = useMemo(() => data.positions.filter((item) => {
    const haystack = `${text(item.name)} ${text(item.symbol)} ${text(item.instrument_id)} ${text(item.listing_id)}`.toLowerCase();
    return haystack.includes(query.toLowerCase());
  }), [data.positions, query]);

  function navigate(id: PageId) { setPage(id); setMobileOpen(false); setQuery(''); }

  function exportTransactions() {
    const lines = [['Identifiant', 'Date', 'Libellé', 'Type', 'Montant', 'Devise', 'Environnement'], ...data.transactions.map((row) => [
      text(row.transaction_id), text(row.occurred_at), text(row.description), text(row.side),
      text(asRecord(row.amount).amount, text(row.amount)), text(asRecord(row.amount).currency, text(data.fund?.base_currency, 'EUR')),
      isLive ? `API ${text(data.environment, 'locale')}` : 'DÉMO SYNTHÉTIQUE',
    ])];
    const csv = lines.map((line) => line.map((cell) => `"${cell.replaceAll('"', '""')}"`).join(';')).join('\r\n');
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([`\uFEFF${csv}`], { type: 'text/csv;charset=utf-8' }));
    link.download = `hermes-transactions-${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    URL.revokeObjectURL(link.href);
  }

  return <div className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
    <aside className={`sidebar ${mobileOpen ? 'mobile-open' : ''}`}>
      <div className="sidebar-top"><BrandMark /><button className="icon-button collapse-button" aria-label="Réduire le menu" onClick={() => setCollapsed(!collapsed)}><ChevronLeft size={17} /></button></div>
      <button className="fund-switcher" onClick={() => setApiModal(true)} title="Changer de source ou de fonds">
        <span className="fund-avatar">{fundName.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase() || 'HC'}</span><span className="fund-switch-copy"><strong>{fundName}</strong><small>{isLive ? text(data.fund?.mode, 'PAPER') : 'ESPACE SYNTHÉTIQUE'}</small></span><ChevronDown size={15} className="switch-chevron" />
      </button>
      <div className="nav-scroll">
        {navigation.map((group) => <div className="nav-group" key={group.label}>
          <div className="nav-caption">{group.label}</div>
          {group.items.map((item) => <button key={item.id} className={`nav-item ${page === item.id ? 'active' : ''}`} onClick={() => navigate(item.id)} title={collapsed ? item.label : undefined}>
            <item.icon size={18} strokeWidth={1.8} /><span>{item.label}</span>{item.badge && <b>{item.badge}</b>}
          </button>)}
        </div>)}
        <div className="sidebar-note"><div className="sidebar-note-icon"><ShieldCheck size={15} /></div><div><strong>Mode protégé</strong><span>Simulation uniquement</span></div></div>
      </div>
      <div className="sidebar-bottom"><button className="nav-item support-item" onClick={() => setPage('services')}><CircleHelp size={18} /><span>Centre d’aide</span></button>
        <div className="profile-row"><div className="avatar">HC</div><div className="profile-text"><strong>{isLive ? 'Session locale' : 'Hermes Lab'}</strong><span>{isLive ? 'Accès authentifié' : 'Espace de démonstration'}</span></div><MoreHorizontal size={17} /></div>
      </div>
    </aside>
    {mobileOpen && <button className="mobile-scrim" aria-label="Fermer la navigation" onClick={() => setMobileOpen(false)} />}
    <main className="main-content">
      <header className="topbar">
        <div className="topbar-left"><button className="icon-button mobile-menu-button" aria-label="Ouvrir le menu" onClick={() => setMobileOpen(true)}><Menu size={19} /></button><div className="breadcrumbs"><span>Hermes Capital</span><span className="crumb-separator">/</span><strong>{activeTitle}</strong></div></div>
        <div className="topbar-actions"><div className="secure-indicator"><span className="secure-dot" />LOCAL &amp; SÉCURISÉ</div><button className="icon-button notification-button" aria-label="Notifications"><Bell size={18} /><i /></button><button className="avatar top-avatar" aria-label="Profil">HC</button></div>
      </header>
      <div className="page-body">
        <div className="page-heading"><div><div className="eyebrow">CONSOLE DE GESTION <span className="eyebrow-line" /></div><h1>{activeTitle}</h1><p className="page-subtitle">{pageDescription(page)}</p></div>
          <div className="heading-actions"><button className="button button-quiet hide-mobile" onClick={refresh}><RefreshCw size={15} className={connection === 'connecting' ? 'spin' : ''} />Actualiser</button><button className="button button-primary" onClick={() => isLive ? exportTransactions() : setApiModal(true)}>{isLive ? <><Download size={15} />Exporter</> : <><LockKeyhole size={15} />Connecter l’API</>}</button></div>
        </div>
        <div className={`mode-banner ${isLive ? 'mode-live' : ''}`}>
          <span className="mode-icon">{isLive ? <ShieldCheck size={16} /> : <Sparkles size={16} />}</span>
          <div><strong>{isLive ? 'Données de l’API locale' : 'Données de démonstration synthétiques'}</strong><span>{isLive ? `Lecture seule · ${text(data.environment, 'environnement local')} · aucune opération ne sera envoyée.` : 'Valeurs fictives pour aperçu UI — ne représentent aucun portefeuille réel.'}</span></div>
          <span className="mode-state">{isLive ? 'CONNECTÉ' : 'APERÇU'}</span>
        </div>
        {error && <div className={`notice ${connection === 'error' ? 'notice-error' : 'notice-info'}`} role="status"><span>{error}</span><button className="icon-button" aria-label="Fermer" onClick={() => setError('')}><X size={15} /></button></div>}
        {connection === 'error' ? <ConnectionError onRetry={() => setApiModal(true)} /> : <PageContent page={page} data={data} isLive={isLive} filteredPositions={filteredPositions} query={query} setQuery={setQuery} onConnect={() => setApiModal(true)} onExport={exportTransactions} />}
        <footer className="page-footer"><span><ShieldCheck size={13} /> Hermes Capital · local-first · PAPER uniquement</span><span>Dernière vérification {new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit' }).format(lastRefresh)} <span className="footer-dot">·</span> v0.8.0-dev · M09 aperçu</span></footer>
      </div>
    </main>
    {apiModal && <ApiModal token={apiToken} setToken={setApiToken} onClose={() => setApiModal(false)} onConnect={connectApi} onDisconnect={isLive ? disconnectApi : undefined} connecting={connection === 'connecting'} />}
  </div>;
}

function pageDescription(page: PageId): string {
  const descriptions: Record<PageId, string> = {
    overview: 'Un aperçu clair de votre environnement d’investissement simulé.',
    portfolio: 'Positions, valorisations et liquidités du fonds sélectionné.',
    transactions: 'Journal comptable en lecture seule, servi par le ledger Hermes.',
    allocation: 'Répartition indicative du portefeuille par classe et devise.',
    performance: 'Historique des valorisations connues, sans recalcul côté navigateur.',
    fund: 'Identité, mandat et paramètres de l’environnement courant.',
    services: 'Disponibilité des composants et limites opérationnelles.',
  };
  return descriptions[page];
}

function PageContent({ page, data, isLive, filteredPositions, query, setQuery, onConnect, onExport }: {
  page: PageId; data: DashboardData; isLive: boolean; filteredPositions: RecordValue[]; query: string;
  setQuery: (value: string) => void; onConnect: () => void; onExport: () => void;
}) {
  if (page === 'overview') return <Overview data={data} isLive={isLive} onConnect={onConnect} />;
  if (page === 'portfolio') return <Portfolio data={data} isLive={isLive} positions={filteredPositions} query={query} setQuery={setQuery} />;
  if (page === 'transactions') return <Transactions data={data} isLive={isLive} onExport={onExport} />;
  if (page === 'allocation') return <Allocation data={data} isLive={isLive} />;
  if (page === 'performance') return <Performance data={data} isLive={isLive} />;
  if (page === 'fund') return <FundSettings data={data} isLive={isLive} />;
  return <Services data={data} isLive={isLive} onConnect={onConnect} />;
}

function Overview({ data, isLive, onConnect }: { data: DashboardData; isLive: boolean; onConnect: () => void }) {
  const summary = data.summary;
  const currency = text(data.fund?.base_currency ?? summary?.currency, 'EUR');
  const nav = summary?.nav;
  const performance = summary?.simple_return;
  const positions = data.positions.slice(0, 4);
  const snapshots = [...data.valuations].sort((left, right) => text(left.valuation_as_of).localeCompare(text(right.valuation_as_of)));
  const validSnapshots = snapshots.filter((snapshot) => numeric(snapshot.nav) !== null);
  const snapshotPoints = validSnapshots.map((snapshot) => numeric(snapshot.nav) ?? 0);
  const chartPoints = isLive ? snapshotPoints : [120180, 120760, 120410, 121090, 120820, 121460, 121180, 121920, 121710, 122330, 122020, 122860, 122590, 123240, 123080, 123710, 123590, 124380, 124090, 124860, 125140, 125020, 126010, 126280, 127410, 127080, 128450.72];
  const chartMin = chartPoints.length ? Math.min(...chartPoints) : 0;
  const chartMax = chartPoints.length ? Math.max(...chartPoints) : 0;
  const yLabels = [chartMax, chartMin + (chartMax - chartMin) * 2 / 3, chartMin + (chartMax - chartMin) / 3, chartMin].map((value) => money(String(value), currency));
  const xIndexes = [0, .25, .5, .75, 1].map((ratio) => Math.min(validSnapshots.length - 1, Math.round((validSnapshots.length - 1) * ratio)));
  const xLabels = xIndexes.map((index) => validSnapshots[index] ? new Intl.DateTimeFormat('fr-FR', { day: '2-digit', month: 'short' }).format(new Date(text(validSnapshots[index].valuation_as_of))) : '—');
  return <>
    {!isLive && <div className="demo-readiness"><span className="demo-readiness-icon"><Zap size={15} /></span><span><strong>Votre espace est prêt à explorer.</strong> Connectez l’API locale pour remplacer ces exemples par les données autorisées de votre fonds.</span><button onClick={onConnect}>Configurer <ArrowRight size={14} /></button></div>}
    <section className="metric-grid">
      <MetricCard label="Valeur nette (NAV)" value={money(nav, currency)} detail={isLive ? `Révision comptable #${text(summary?.accounting_revision)}` : 'Valorisation synthétique'} icon={WalletCards} tone="mint" chip={text(summary?.quality, 'DEMO')} />
      <MetricCard label="Performance simple" value={percent(performance)} detail={isLive ? 'Calculée par la valorisation M05' : 'Sur la période simulée'} icon={BarChart3} tone="violet" delta={percent(performance)} />
      <MetricCard label="Liquidités disponibles" value={money(summary?.available_cash, currency)} detail={`${money(summary?.reserved_cash, currency)} réservés`} icon={ArrowDownLeft} tone="blue" />
      <MetricCard label="Positions ouvertes" value={String(data.positions.length)} detail={isLive ? 'Depuis le ledger M03' : 'Actifs synthétiques'} icon={BriefcaseBusiness} tone="amber" />
    </section>
    <div className="content-grid overview-grid">
      <section className="panel performance-panel"><div className="panel-heading"><div><div className="section-kicker">ÉVOLUTION DU FONDS</div><h2>Valeur du portefeuille</h2></div><button className="select-pill">30 derniers jours <ChevronDown size={14} /></button></div>
        <div className="chart-legend"><span className="legend-dot" />NAV du fonds <strong>{money(nav, currency)}</strong><span className="chart-asof"><Clock3 size={12} />{isLive ? dateTime(summary?.valuation_as_of) : 'Données fictives'}</span></div>
        {chartPoints.length >= 2 ? <>
          <HeroChart points={chartPoints} yLabels={yLabels} />
          <div className="chart-axis">{(isLive ? xLabels : ['22 nov.', '29 nov.', '06 déc.', '13 déc.', '20 déc.']).map((label, index) => <span key={`${label}-${index}`}>{label}</span>)}</div>
        </> : <div className="history-empty compact-history"><div className="history-icon"><Clock3 size={18} /></div><strong>Aucun historique de valorisation</strong><p>La courbe apparaîtra après l’enregistrement de plusieurs snapshots M05.</p></div>}
        <div className="chart-summary"><div><span>Performance simple</span><strong className="positive-text">{percent(performance)}</strong></div><div><span>Plus haut observé</span><strong>{money(chartPoints.length ? String(chartMax) : null, currency)}</strong></div><div><span>Source</span><strong>{isLive ? 'Snapshots M05' : 'Simulation fictive'}</strong></div></div>
      </section>
      <section className="panel allocation-panel"><div className="panel-heading"><div><div className="section-kicker">RÉPARTITION</div><h2>Allocation du fonds</h2></div><button className="more-button" aria-label="Plus d’options"><MoreHorizontal size={19} /></button></div>
        <div className="donut-wrap"><DonutChart rows={allocationRows(data, isLive)} /><div className="donut-center"><strong>{data.positions.length}</strong><span>lignes</span></div></div>
        <div className="allocation-legend">{allocationRows(data, isLive).slice(0, 4).map((item) => <div className="allocation-legend-row" key={item.label}><span className={`allocation-color ${item.color}`} /><span>{item.label}</span><strong>{percent(item.weight, true)}</strong></div>)}</div>
        <button className="text-link" onClick={() => window.dispatchEvent(new CustomEvent('hc:navigate', { detail: 'allocation' }))}>Voir l’allocation complète <ArrowRight size={14} /></button>
      </section>
    </div>
    <section className="panel holdings-panel"><div className="panel-heading"><div><div className="section-kicker">VUE RAPIDE</div><h2>Principales positions</h2></div><button className="text-link" onClick={() => window.dispatchEvent(new CustomEvent('hc:navigate', { detail: 'portfolio' }))}>Tout le portefeuille <ArrowRight size={14} /></button></div>
      <HoldingsTable rows={positions} isLive={isLive} />
    </section>
  </>;
}

function MetricCard({ label, value, detail, icon: Icon, tone, chip, delta }: { label: string; value: string; detail: string; icon: LucideIcon; tone: string; chip?: string; delta?: string }) {
  return <article className="metric-card"><div className="metric-top"><span>{label}</span><span className={`metric-icon ${tone}`}><Icon size={17} /></span></div><div className="metric-value">{value}</div><div className="metric-bottom"><span>{detail}</span>{chip ? <span className="small-chip">{chip}</span> : delta && <span className="metric-delta"><ArrowUpRight size={12} />{delta}</span>}</div></article>;
}

function HeroChart({ points, yLabels }: { points: number[]; yLabels: string[] }) {
  const width = 760; const height = 192;
  const spread = Math.max(...points) - Math.min(...points);
  const padding = spread === 0 ? Math.max(Math.abs(points[0]) * .03, 1) : spread * .08;
  const min = Math.min(...points) - padding; const max = Math.max(...points) + padding;
  const range = max - min || 1;
  const coords = points.map((point, index) => `${(index / (points.length - 1)) * width},${height - ((point - min) / range) * height}`).join(' ');
  const path = `M ${coords.split(' ').join(' L ')}`;
  return <div className="hero-chart"><svg viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" role="img" aria-label="Historique des valeurs de snapshots"><defs><linearGradient id="chartFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="#41dfbb" stopOpacity=".22" /><stop offset="100%" stopColor="#41dfbb" stopOpacity="0" /></linearGradient></defs>
    {[0.25, 0.5, 0.75, 1].map((ratio) => <line key={ratio} x1="0" x2={width} y1={height * ratio} y2={height * ratio} className="chart-gridline" />)}
    <path d={`${path} L ${width},${height} L 0,${height} Z`} fill="url(#chartFill)" /><path d={path} fill="none" stroke="#40dfbb" strokeWidth="2.8" vectorEffect="non-scaling-stroke" strokeLinecap="round" strokeLinejoin="round" />
    <circle cx={width} cy={height - ((points.at(-1)! - min) / range) * height} r="4.5" fill="#0a111a" stroke="#62f0cd" strokeWidth="2.5" vectorEffect="non-scaling-stroke" />
  </svg><div className="chart-y-labels">{yLabels.map((label, index) => <span key={`${label}-${index}`}>{label}</span>)}</div></div>;
}

function DonutChart({ rows }: { rows: { label: string; weight: number; amount: unknown; color: string }[] }) {
  const circumference = 2 * Math.PI * 58;
  const colors: Record<string, string> = { mint: '#40dfbb', violet: '#a78bfa', blue: '#67a7ff', amber: '#f4be69', rose: '#fb7185' };
  const total = rows.reduce((sum, row) => sum + Math.max(0, row.weight), 0);
  let offset = 0;
  const segments = rows.map((row) => {
    const length = total > 0 ? (Math.max(0, row.weight) / total) * circumference : 0;
    const segment = { ...row, length, offset, stroke: colors[row.color] ?? colors.mint };
    offset += length;
    return segment;
  });
  return <div className="donut-chart"><svg viewBox="0 0 150 150" role="img" aria-label="Répartition calculée à partir des lignes d’allocation reçues"><circle cx="75" cy="75" r="58" fill="none" stroke="#222e40" strokeWidth="15" />{segments.map((segment) => <circle key={segment.label} cx="75" cy="75" r="58" fill="none" stroke={segment.stroke} strokeWidth="15" strokeDasharray={`${segment.length} ${circumference}`} strokeDashoffset={-segment.offset} transform="rotate(-90 75 75)" />)}</svg></div>;
}

function allocationRows(data: DashboardData, isLive = false): { label: string; weight: number; amount: unknown; color: string }[] {
  const colors = ['mint', 'violet', 'blue', 'amber', 'rose'];
  if (!data.allocations.length || !data.allocations[0].label) return isLive ? [] : demoData.allocations as { label: string; weight: number; amount: unknown; color: string }[];
  return data.allocations.map((item, index) => {
    const rawWeight = numeric(item.weight ?? item.percentage) ?? 0;
    const normalizedWeight = Math.abs(rawWeight) <= 1 ? rawWeight * 100 : rawWeight;
    return { label: text(item.label ?? item.category ?? item.asset_class, `Catégorie ${index + 1}`), weight: normalizedWeight, amount: item.amount, color: colors[index % colors.length] };
  });
}

function HoldingsTable({ rows, isLive }: { rows: RecordValue[]; isLive: boolean }) {
  if (rows.length === 0) return <EmptyState title="Aucune position disponible" detail={isLive ? 'Le service n’a renvoyé aucune position autorisée.' : 'Les positions de démonstration apparaîtront ici.'} />;
  return <div className="table-scroll"><table><thead><tr><th>ACTIF</th><th>QUANTITÉ</th><th>COURS INDICATIF</th><th>VALEUR DE MARCHÉ</th><th>JOUR</th><th>QUALITÉ</th></tr></thead><tbody>
    {rows.map((row, index) => <tr key={text(row.position_id, text(row.instrument_id, String(index)))}><td><div className="asset-cell"><div className={`asset-icon asset-${index % 5}`}>{text(row.symbol, text(row.instrument_id, 'HC')).slice(0, 2).toUpperCase()}</div><div><strong>{text(row.name, text(row.instrument_id, 'Instrument'))}</strong><span>{text(row.symbol, text(row.listing_id, text(row.instrument_id)))}</span></div></div></td><td className="mono">{text(row.quantity_total)}</td><td className="mono">{money(row.market_price, text(asRecord(row.market_price).currency, 'EUR'))}</td><td className="mono value-cell">{money(row.market_value_base, text(asRecord(row.market_value_base).currency, 'EUR'))}</td><td><span className={`change ${numeric(row.change) !== null && (numeric(row.change) ?? 0) < 0 ? 'negative-text' : 'positive-text'}`}>{row.change === undefined ? '—' : percent(row.change, true)}</span></td><td><span className={`quality-pill ${isLive ? 'quality-live' : 'quality-demo'}`}>{text(row.valuation_quality, isLive ? 'INDISPONIBLE' : 'SYNTHÉTIQUE')}</span></td></tr>)}
  </tbody></table></div>;
}

function Portfolio({ data, isLive, positions, query, setQuery }: { data: DashboardData; isLive: boolean; positions: RecordValue[]; query: string; setQuery: (value: string) => void }) {
  const currency = text(data.fund?.base_currency ?? data.summary?.currency, 'EUR');
  return <><div className="portfolio-summary-strip"><div><span>Valeur du portefeuille</span><strong>{money(data.summary?.nav, currency)}</strong></div><div><span>Valeur des positions</span><strong>{money(data.summary?.market_value, currency)}</strong></div><div><span>Liquidités disponibles</span><strong>{money(data.summary?.available_cash, currency)}</strong></div><div><span>Nombre de lignes</span><strong>{data.positions.length}</strong></div></div>
    <section className="panel holdings-panel full-panel"><div className="panel-heading"><div><div className="section-kicker">ACTIFS DU FONDS</div><h2>Positions ouvertes <span className="count-chip">{positions.length}</span></h2></div><label className="search-field"><Search size={15} /><input aria-label="Rechercher un actif" placeholder="Rechercher un actif…" value={query} onChange={(event) => setQuery(event.target.value)} /><kbd>⌘ K</kbd></label></div>
      <HoldingsTable rows={positions} isLive={isLive} /></section>
    <section className="info-callout"><ShieldCheck size={18} /><div><strong>Calculs financiers conservés côté serveur</strong><p>Le navigateur ne recalcule ni NAV, ni performance, ni cours. Les montants ci-dessus sont fournis par {isLive ? 'les services M03–M06 de l’API locale' : 'un jeu de données synthétique explicitement fictif'}.</p></div></section>
  </>;
}

function Transactions({ data, isLive, onExport }: { data: DashboardData; isLive: boolean; onExport: () => void }) {
  return <section className="panel holdings-panel full-panel"><div className="panel-heading"><div><div className="section-kicker">LEDGER M03</div><h2>Activité récente</h2></div><button className="button button-quiet" onClick={onExport}><Download size={15} />Exporter CSV</button></div>
    {data.transactions.length === 0 ? <EmptyState title="Aucune transaction à afficher" detail={isLive ? 'Aucun résultat pour ce fonds ou ce principal.' : 'Aucune transaction de démonstration.'} /> : <div className="table-scroll"><table><thead><tr><th>RÉFÉRENCE</th><th>OPÉRATION</th><th>DATE</th><th>QUANTITÉ</th><th>MONTANT</th><th>ÉTAT</th></tr></thead><tbody>{data.transactions.map((row, index) => {
      const side = text(row.side, 'BOOKED'); const positive = ['INCOME', 'CREDIT', 'DEPOSIT'].includes(side);
      return <tr key={text(row.transaction_id, String(index))}><td className="mono muted-cell">{text(row.transaction_id, '—')}</td><td><div className="transaction-name"><span className={`transaction-icon ${positive ? 'income' : ''}`}>{positive ? <ArrowDownLeft size={15} /> : <ArrowUpRight size={15} />}</span><div><strong>{text(row.description, side)}</strong><span>{text(row.instrument_id, 'Mouvement de trésorerie')}</span></div></div></td><td className="date-cell">{dateTime(row.occurred_at)}</td><td className="mono">{text(row.quantity, '—')}</td><td className="mono value-cell">{money(row.amount, text(asRecord(row.amount).currency, 'EUR'))}</td><td><span className={`status-pill ${text(row.status).toLowerCase()}`}>{text(row.status, 'COMPTABILISÉ')}</span></td></tr>;
    })}</tbody></table></div>}
    <div className="panel-footnote"><ShieldCheck size={14} />Affichage en lecture seule · source {isLive ? 'ledger M03' : 'simulation synthétique'} · {data.transactions.length} lignes chargées</div>
  </section>;
}

function Allocation({ data, isLive }: { data: DashboardData; isLive: boolean }) {
  const rows = allocationRows(data, isLive); const total = rows.reduce((sum, row) => sum + row.weight, 0);
  return <div className="content-grid allocation-page-grid"><section className="panel allocation-detail-panel"><div className="panel-heading"><div><div className="section-kicker">EXPOSITION PAR CATÉGORIE</div><h2>Répartition du portefeuille</h2></div><span className="quality-pill quality-demo">{isLive ? 'DONNÉES API' : 'SYNTHÉTIQUE'}</span></div><div className="allocation-total"><strong>{money(data.summary?.nav, text(data.summary?.currency, 'EUR'))}</strong><span>Valeur nette affichée · poids total {percent(total, true)}</span></div>
      {rows.length ? <div className="allocation-bars">{rows.map((row) => <div className="allocation-bar-row" key={row.label}><div className="allocation-bar-label"><div><span className={`allocation-color ${row.color}`} /><strong>{row.label}</strong></div><span className="mono">{money(row.amount, text(data.summary?.currency, 'EUR'))}</span></div><div className="bar-track"><span className={row.color} style={{ width: `${Math.max(0, Math.min(100, row.weight))}%` }} /></div><div className="allocation-bar-foot"><span>{percent(row.weight, true)} du portefeuille</span><span>{isLive ? 'M05 / M06' : 'Valeur exemple'}</span></div></div>)}</div> : <EmptyState title="Allocation non disponible" detail="Aucune ligne d’allocation persistée pour ce fonds." />}
    </section><section className="panel allocation-side-panel"><div className="section-kicker">LECTURE DU RISQUE</div><h2>À garder en tête</h2><div className="risk-note"><span className="risk-note-icon"><ShieldCheck size={16} /></span><div><strong>Pas de score de risque calculé</strong><p>Cette vue montre une répartition descriptive. Elle ne constitue ni une mesure complète du risque, ni une recommandation.</p></div></div><div className="side-detail"><span>Source des montants</span><strong>{isLive ? 'Valorisation serveur' : 'Données synthétiques'}</strong></div><div className="side-detail"><span>Portefeuille officiel</span><strong>Non · environnement PAPER</strong></div></section></div>;
}

function Performance({ data, isLive }: { data: DashboardData; isLive: boolean }) {
  const currency = text(data.summary?.currency, 'EUR');
  const snapshots = [...data.valuations].sort((left, right) => text(left.valuation_as_of).localeCompare(text(right.valuation_as_of))).filter((item) => numeric(item.nav) !== null);
  const points = snapshots.map((item) => numeric(item.nav) ?? 0);
  const low = points.length ? Math.min(...points) : 0;
  const high = points.length ? Math.max(...points) : 0;
  const labels = [high, low + (high - low) * 2 / 3, low + (high - low) / 3, low].map((value) => money(String(value), currency));
  const indexes = [0, .25, .5, .75, 1].map((ratio) => Math.min(snapshots.length - 1, Math.round((snapshots.length - 1) * ratio)));
  return <><div className="metric-grid performance-metrics"><MetricCard label="Valeur nette affichée" value={money(data.summary?.nav, currency)} detail={isLive ? dateTime(data.summary?.valuation_as_of) : 'Instantané fictif'} icon={WalletCards} tone="mint" />
      <MetricCard label="Performance simple" value={percent(data.summary?.simple_return)} detail={isLive ? 'Fournie par M05' : 'Valeur d’exemple'} icon={BarChart3} tone="violet" />
      <MetricCard label="Résultat économique" value={money(data.summary?.economic_result, currency)} detail={isLive ? `Révision #${text(data.summary?.accounting_revision)}` : 'Exemple uniquement'} icon={Activity} tone="blue" />
      <MetricCard label="Fraîcheur" value={isLive ? text(data.summary?.quality, 'NON ÉVALUÉE') : 'DÉMO'} detail={isLive ? `As of ${dateTime(data.summary?.valuation_as_of)}` : 'Aucune cotation réelle'} icon={Clock3} tone="amber" /></div>
    <section className="panel performance-panel full-panel"><div className="panel-heading"><div><div className="section-kicker">SÉRIE DES VALORISATIONS</div><h2>Historique connu</h2></div><span className="select-pill">Snapshots M05 <ChevronDown size={14} /></span></div>
      {points.length >= 2 ? <><div className="chart-legend"><span className="legend-dot" />NAV enregistrée <strong>{money(String(points.at(-1)), currency)}</strong></div><HeroChart points={points} yLabels={labels} /><div className="chart-axis">{indexes.map((index, position) => <span key={`${index}-${position}`}>{snapshots[index] ? new Intl.DateTimeFormat('fr-FR', { day: '2-digit', month: 'short' }).format(new Date(text(snapshots[index].valuation_as_of))) : '—'}</span>)}</div><div className="panel-footnote"><ShieldCheck size={14} />Données enregistrées côté serveur · aucune interpolation ou performance calculée par le navigateur</div></> : <div className="history-empty"><div className="history-icon"><BarChart3 size={20} /></div><strong>{isLive ? 'Plusieurs snapshots sont nécessaires' : 'Aucun historique réel dans cet aperçu'}</strong><p>{isLive ? 'Aucune courbe ne sera fabriquée. L’historique apparaîtra quand le backend exposera au moins deux snapshots M05 persistés.' : 'La courbe de la vue d’ensemble est une illustration synthétique clairement signalée. Aucun historique de portefeuille réel n’est inventé ici.'}</p></div>}
    </section>
  </>;
}

function FundSettings({ data, isLive }: { data: DashboardData; isLive: boolean }) {
  const fund: Fund = data.fund ?? { fund_id: '' };
  return <div className="settings-grid"><section className="panel settings-panel"><div className="section-kicker">IDENTITÉ</div><h2>Fonds sélectionné</h2><div className="settings-rows"><SettingRow label="Nom du fonds" value={text(fund.name ?? fund.fund_name)} /><SettingRow label="Identifiant" value={text(fund.fund_id)} mono /><SettingRow label="Devise de base" value={text(fund.base_currency, 'EUR')} /><SettingRow label="Mode d’exécution" value={text(fund.mode, 'PAPER')} /><SettingRow label="État" value={text(fund.status, 'ACTIVE')} /></div></section>
    <section className="panel settings-panel"><div className="section-kicker">GARDE-FOUS</div><h2>Limites actives</h2><div className="guard-list"><GuardRow title="Trading réel" state="Désactivé" /><GuardRow title="Dépôts et retraits externes" state="Non disponibles" /><GuardRow title="Rafraîchissement réseau implicite" state="Désactivé" /><GuardRow title="Écritures depuis le navigateur" state="Interdites" /></div></section>
    <section className="panel settings-panel settings-wide"><div className="section-kicker">CONNEXION</div><h2>Source de données</h2><div className="source-row"><span className={`source-orb ${isLive ? 'online' : ''}`}><Activity size={17} /></span><div><strong>{isLive ? 'API Hermes locale' : 'Démonstration synthétique'}</strong><span>{isLive ? `Environnement ${text(data.environment, 'local')} · transport same-origin` : 'Les nombres de démonstration sont fictifs.'}</span></div><span className={`status-pill ${isLive ? 'settled' : 'pending'}`}>{isLive ? 'CONNECTÉ' : 'APERÇU'}</span></div><div className="settings-disclaimer"><ShieldCheck size={15} />{isLive ? 'Le bearer est conservé en session uniquement et n’est jamais écrit dans localStorage.' : 'La connexion à une API nécessite un principal explicitement provisionné côté serveur.'}</div></section></div>;
}
function SettingRow({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) { return <div className="setting-row"><span>{label}</span><strong className={mono ? 'mono' : ''}>{value}</strong></div>; }
function GuardRow({ title, state }: { title: string; state: string }) { return <div className="guard-row"><span className="guard-check"><Check size={13} /></span><span>{title}</span><strong>{state}</strong></div>; }

function Services({ data, isLive, onConnect }: { data: DashboardData; isLive: boolean; onConnect: () => void }) {
  const financialReady = Boolean(data.serviceStatus?.financial_reads_available);
  const marketReady = Boolean(data.serviceStatus?.market_reads_available);
  const rows = [
    { name: 'API HTTP locale', description: 'FastAPI · bearer · loopback', state: isLive ? 'Connectée' : 'Non connectée', good: isLive, icon: Activity },
    { name: 'Ledger comptable', description: 'M03 · base et lectures financières', state: isLive ? (financialReady ? 'Disponible' : 'Indisponible') : 'Simulation', good: isLive ? financialReady : true, icon: BookOpen },
    { name: 'Broker PAPER', description: 'M04 · interface sans mutation d’ordre', state: 'Lecture seule', good: true, icon: BriefcaseBusiness },
    { name: 'Valorisation', description: 'M05 · snapshots persistés', state: isLive ? (data.valuations.length ? `${data.valuations.length} snapshot(s)` : 'Aucun snapshot') : 'Données fictives', good: isLive ? data.valuations.length > 0 : true, icon: BarChart3 },
    { name: 'Données de marché', description: 'M06 · aucun refresh depuis le dashboard', state: isLive ? (marketReady ? 'Disponible' : 'Indisponible') : 'Offline-first', good: isLive ? marketReady : true, icon: Gauge },
  ];
  return <><section className="panel services-panel"><div className="panel-heading"><div><div className="section-kicker">OBSERVABILITÉ</div><h2>État des composants</h2></div><span className={`status-pill ${isLive ? 'settled' : 'pending'}`}><span className="status-dot" />{isLive ? 'SESSION LOCALE' : 'APERÇU'}</span></div>
      <div className="service-list">{rows.map(({ name, description, state, good, icon: Icon }) => <div className="service-row" key={name}><div className="service-icon"><Icon size={17} /></div><div className="service-copy"><strong>{name}</strong><span>{description}</span></div><span className={`service-indicator ${good ? 'good' : 'neutral'}`}><i />{state}</span><ChevronDown size={15} className="service-chevron" /></div>)}</div>
      <div className="service-footnote"><LockKeyhole size={14} />Cette page ne démarre pas de worker et n’effectue aucune mutation. La disponibilité réelle est montrée uniquement après connexion authentifiée.</div>
    </section><div className="security-card"><div className="security-badge"><ShieldCheck size={19} /></div><div><strong>Frontière de sécurité active</strong><p>Le navigateur accède à l’API versionnée via same-origin. Les scopes et autorisations restent vérifiés côté serveur; les credentials ne sont pas inclus dans l’URL.</p></div>{!isLive && <button className="button button-quiet" onClick={onConnect}>Connecter <ArrowRight size={14} /></button>}</div></>;
}

function EmptyState({ title, detail }: { title: string; detail: string }) { return <div className="empty-state"><div className="empty-icon"><BriefcaseBusiness size={18} /></div><strong>{title}</strong><span>{detail}</span></div>; }
function ConnectionError({ onRetry }: { onRetry: () => void }) { return <div className="connection-error"><div className="error-icon"><Activity size={19} /></div><div><h2>Connexion API indisponible</h2><p>L’interface n’affiche pas de valeurs de démonstration dans ce mode, afin de ne pas les confondre avec les données du serveur. Vérifiez que l’API locale écoute sur 127.0.0.1:8766, que la migration M08 est appliquée et que le principal a les scopes requis.</p><button className="button button-primary" onClick={onRetry}><RefreshCw size={14} />Réessayer la connexion</button></div></div>; }

function ApiModal({ token, setToken, onClose, onConnect, onDisconnect, connecting }: { token: string; setToken: (value: string) => void; onClose: () => void; onConnect: (event?: FormEvent) => void; onDisconnect?: () => void; connecting: boolean }) {
  return <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}><section className="connect-modal" role="dialog" aria-modal="true" aria-labelledby="connect-title"><div className="modal-top"><div className="modal-icon"><LockKeyhole size={18} /></div><button className="icon-button" aria-label="Fermer" onClick={onClose}><X size={18} /></button></div><div className="section-kicker">API LOCALE · M08</div><h2 id="connect-title">Connecter votre espace</h2><p>Utilisez un bearer créé par un administrateur Hermes. Le token est conservé dans la session du navigateur uniquement.</p>
    <form onSubmit={onConnect}><label className="field-label" htmlFor="bearer-token">Bearer token</label><input id="bearer-token" type="password" autoComplete="off" placeholder="hc_…" value={token} onChange={(event) => setToken(event.target.value)} /><div className="form-hint"><ShieldCheck size={13} />Transmis au proxy same-origin vers l’API locale ; aucune URL externe.</div><button className="button button-primary connect-submit" type="submit" disabled={connecting}>{connecting ? <><RefreshCw size={15} className="spin" />Connexion…</> : <><LockKeyhole size={15} />Connexion sécurisée</>}</button></form>
    {onDisconnect && <button className="disconnect-link" onClick={onDisconnect}>Déconnecter et revenir aux données de démonstration</button>}
    <div className="modal-boundary"><span className="secure-dot" />Lecture seule dans M09 · aucune commande financière disponible</div>
  </section></div>;
}

export default App;

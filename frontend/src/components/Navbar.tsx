import {
  ClipboardCheck,
  Compass,
  MessageSquareHeart,
  PackageCheck,
  ShieldCheck,
  ShoppingBag,
} from 'lucide-react';

export type TabId = 'chat' | 'discover' | 'menu' | 'cart' | 'orders' | 'eval';

interface NavbarProps {
  activeTab: TabId;
  onSelectTab: (tab: TabId) => void;
  cartCount: number;
  orderCount: number;
  hasCartAlert: boolean;
}

const NAV_ITEMS: Array<{ id: TabId; label: string; icon: typeof Compass }> = [
  { id: 'chat', label: 'Genie Chat', icon: MessageSquareHeart },
  { id: 'discover', label: 'Discover', icon: Compass },
  { id: 'cart', label: 'Cart', icon: ShoppingBag },
  { id: 'orders', label: 'Orders', icon: PackageCheck },
  { id: 'eval', label: 'Safety & Eval', icon: ClipboardCheck },
];

export function Navbar({
  activeTab,
  onSelectTab,
  cartCount,
  orderCount,
  hasCartAlert,
}: NavbarProps) {
  return (
    <header className="sticky top-0 z-40 border-b border-[#E8E0D5] bg-[#FAF7F2]/92 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <button
          type="button"
          onClick={() => onSelectTab('chat')}
          className="flex items-center gap-2.5 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-[#D95D24] rounded-xl"
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#D95D24] text-white shadow-sm">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <div className="font-display text-lg font-bold leading-none tracking-tight text-[#1E1A16]">
              Twiggy Genie
            </div>
            <div className="mt-0.5 text-[11px] font-medium text-[#665C52]">
              Safety-first AI food assistant
            </div>
          </div>
        </button>

        <nav className="flex items-center gap-1 overflow-x-auto" aria-label="Primary">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = activeTab === id || (id === 'discover' && activeTab === 'menu');
            return (
              <button
                key={id}
                type="button"
                onClick={() => onSelectTab(id)}
                className={`relative inline-flex items-center gap-2 rounded-full px-3.5 py-2 text-sm font-medium transition-colors whitespace-nowrap focus:outline-none focus-visible:ring-2 focus-visible:ring-[#D95D24] ${
                  active
                    ? 'bg-[#1E1A16] text-white shadow-sm'
                    : 'text-[#665C52] hover:bg-[#EFE8DE] hover:text-[#1E1A16]'
                }`}
                aria-current={active ? 'page' : undefined}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                <span className="hidden sm:inline">{label}</span>
                {id === 'cart' && cartCount > 0 && (
                  <span
                    className={`ml-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-[11px] font-bold ${
                      hasCartAlert
                        ? 'bg-red-600 text-white'
                        : active
                          ? 'bg-[#D95D24] text-white'
                          : 'bg-[#D95D24] text-white'
                    }`}
                  >
                    {cartCount}
                  </span>
                )}
                {id === 'orders' && orderCount > 0 && (
                  <span
                    className={`ml-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-[11px] font-bold ${
                      active ? 'bg-emerald-500 text-white' : 'bg-[#E5F3EC] text-[#216346]'
                    }`}
                  >
                    {orderCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>
    </header>
  );
}

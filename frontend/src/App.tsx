import { useEffect, useState, useCallback } from 'react';
import { api } from './api';
import type { Cart, Order, UserProfile } from './types';
import { Navbar, type TabId } from './components/Navbar';
import { ProfileBar } from './components/ProfileBar';
import { ChatView } from './views/ChatView';
import { DiscoverView } from './views/DiscoverView';
import { MenuView } from './views/MenuView';
import { CartCheckoutView } from './views/CartCheckoutView';
import { OrdersView } from './views/OrdersView';
import { EvaluationView } from './views/EvaluationView';

const SESSION_KEY = 'twiggy_genie_session_id';

function getSessionId(): string {
  let id = localStorage.getItem(SESSION_KEY);
  if (!id) {
    id = `demo-${Math.random().toString(36).slice(2, 10)}`;
    localStorage.setItem(SESSION_KEY, id);
  }
  return id;
}

export default function App() {
  const [sessionId] = useState<string>(() => getSessionId());
  const [activeTab, setActiveTab] = useState<TabId>('chat');
  const [selectedRestaurantId, setSelectedRestaurantId] = useState<string | null>(null);
  const [profile, setProfile] = useState<UserProfile>({
    city: 'Bengaluru',
    diet: 'veg',
    allergens: ['peanut'],
    budget: null,
  });
  const [cart, setCart] = useState<Cart | null>(null);
  const [orders, setOrders] = useState<Order[]>([]);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast((cur) => (cur === msg ? null : cur)), 3200);
  }, []);

  useEffect(() => {
    api
      .getProfile(sessionId)
      .then((p) => {
        if (p.city || p.allergens.length > 0) {
          setProfile(p);
        } else {
          // Initialize demo session with the spec's recommended demo profile
          const demo: UserProfile = {
            city: 'Bengaluru',
            diet: 'veg',
            allergens: ['peanut'],
            budget: null,
          };
          setProfile(demo);
          api.saveProfile(sessionId, demo).catch(() => {});
        }
      })
      .catch(() => {});

    api.getCart(sessionId).then(setCart).catch(() => {});
    api.listOrders(sessionId).then(setOrders).catch(() => {});
  }, [sessionId]);

  const handleProfileChange = async (next: UserProfile) => {
    setProfile(next);
    try {
      await api.saveProfile(sessionId, next);
      const refreshedCart = await api.getCart(sessionId);
      setCart(refreshedCart);
      if (refreshedCart.has_constraint_violations) {
        showToast('Cart re-validated: one or more items conflict with your updated profile.');
      }
    } catch {
      // keep local state
    }
  };

  const handleAddToCart = async (dishId: string, quantity = 1) => {
    try {
      const updated = await api.addToCart(sessionId, dishId, quantity);
      setCart(updated);
      showToast(`Added ${quantity} × ${dishId} to cart.`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to add item to cart.');
      throw err;
    }
  };

  const handleOpenRestaurant = (restaurantId: string) => {
    setSelectedRestaurantId(restaurantId);
    setActiveTab('menu');
  };

  const handleOrderCreated = (order: Order) => {
    setOrders((prev) => [order, ...prev]);
    setActiveTab('orders');
    showToast(`Order ${order.id} confirmed (demo mode).`);
  };

  const hasCartAlert = Boolean(
    cart && (cart.has_closed_restaurant || cart.has_constraint_violations || cart.has_mixed_restaurants),
  );

  return (
    <div className="min-h-screen bg-[#FAF7F2] text-[#1E1A16]">
      <Navbar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        cartCount={cart?.total_quantity ?? 0}
        orderCount={orders.length}
        hasCartAlert={hasCartAlert}
      />

      <main className="mx-auto max-w-7xl px-4 py-5 sm:px-6 space-y-5 pb-14">
        {activeTab !== 'eval' && activeTab !== 'orders' && (
          <ProfileBar profile={profile} onChange={handleProfileChange} />
        )}

        {activeTab === 'chat' && (
          <ChatView
            profile={profile}
            sessionId={sessionId}
            onAddToCart={handleAddToCart}
            onOpenRestaurant={handleOpenRestaurant}
            onGoToCart={() => setActiveTab('cart')}
            sendMessage={(message, context) =>
              api.sendMessage(sessionId, message, profile, context)
            }
          />
        )}

        {activeTab === 'discover' && (
          <DiscoverView
            defaultCity={profile.city}
            onSelectRestaurant={handleOpenRestaurant}
          />
        )}

        {activeTab === 'menu' && selectedRestaurantId && (
          <MenuView
            restaurantId={selectedRestaurantId}
            profile={profile}
            onBack={() => setActiveTab('discover')}
            onAddToCart={handleAddToCart}
          />
        )}

        {activeTab === 'cart' && (
          <CartCheckoutView
            sessionId={sessionId}
            profile={profile}
            cart={cart}
            onCartUpdated={setCart}
            onOrderCreated={handleOrderCreated}
            onBrowse={() => setActiveTab('discover')}
          />
        )}

        {activeTab === 'orders' && (
          <OrdersView orders={orders} onBrowse={() => setActiveTab('discover')} />
        )}

        {activeTab === 'eval' && <EvaluationView />}
      </main>

      <footer className="border-t border-[#E8E0D5] bg-white/70 py-4 text-center text-[11px] text-[#665C52]">
        Twiggy Genie · India AI Open Round 2 Demo · Dataset values preserved verbatim (120 restaurants, 3,000 dishes) · No live payments, routing, or medical allergen guarantees.
      </footer>

      {toast && (
        <div
          role="status"
          className="fixed bottom-5 right-5 z-50 rounded-full bg-[#1E1A16] px-4 py-2.5 text-xs font-semibold text-white shadow-lg"
        >
          {toast}
        </div>
      )}
    </div>
  );
}

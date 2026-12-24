import { useState, useEffect } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Minus,
  Plus,
  ShieldAlert,
  ShieldCheck,
  ShoppingBag,
  Trash2,
} from 'lucide-react';
import { api } from '../api';
import type { Cart, CheckoutPreview, Order, UserProfile } from '../types';
import { AllergenTags, JainBadge, VegTypeBadge } from '../components/SafetyBadge';

interface CartCheckoutViewProps {
  sessionId: string;
  profile: UserProfile;
  cart: Cart | null;
  onCartUpdated: (cart: Cart) => void;
  onOrderCreated: (order: Order) => void;
  onBrowse: () => void;
}

export function CartCheckoutView({
  sessionId,
  profile,
  cart,
  onCartUpdated,
  onOrderCreated,
  onBrowse,
}: CartCheckoutViewProps) {
  const [preview, setPreview] = useState<CheckoutPreview | null>(null);
  const [secondToken, setSecondToken] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  // Reset confirmation tokens whenever cart or profile changes
  useEffect(() => {
    setPreview(null);
    setSecondToken(null);
    setInfo(null);
  }, [cart?.items_subtotal, cart?.total_quantity, profile.diet, profile.allergens.join(',')]);

  const handleQty = async (itemId: number, nextQty: number) => {
    setBusy(true);
    setError(null);
    try {
      const updated =
        nextQty < 1
          ? await api.removeCartItem(sessionId, itemId)
          : await api.updateCartItem(sessionId, itemId, nextQty);
      onCartUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update quantity');
    } finally {
      setBusy(false);
    }
  };

  const handleClear = async () => {
    setBusy(true);
    setError(null);
    try {
      const updated = await api.clearCart(sessionId);
      onCartUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to clear cart');
    } finally {
      setBusy(false);
    }
  };

  const handlePreview = async () => {
    setBusy(true);
    setError(null);
    setInfo(null);
    setSecondToken(null);
    try {
      const res = await api.checkoutPreview(sessionId, profile);
      setPreview(res);
      onCartUpdated(res.cart);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to revalidate cart');
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmStep1 = async () => {
    if (!preview?.confirmation_token) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.createOrder({
        session_id: sessionId,
        confirmation_token: preview.confirmation_token,
        confirmed: true,
        profile,
      });
      if (res.status === 'awaiting_second_confirmation' && res.second_confirmation_token) {
        setSecondToken(res.second_confirmation_token);
        setInfo(res.message);
      } else if (res.status === 'created' && res.order) {
        const refreshed = await api.getCart(sessionId);
        onCartUpdated(refreshed);
        setPreview(null);
        setSecondToken(null);
        onOrderCreated(res.order);
      } else {
        setInfo(res.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to place order');
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmStep2 = async () => {
    if (!preview?.confirmation_token || !secondToken) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.createOrder({
        session_id: sessionId,
        confirmation_token: preview.confirmation_token,
        confirmed: true,
        second_confirmed: true,
        second_confirmation_token: secondToken,
        profile,
      });
      if (res.status === 'created' && res.order) {
        const refreshed = await api.getCart(sessionId);
        onCartUpdated(refreshed);
        setPreview(null);
        setSecondToken(null);
        onOrderCreated(res.order);
      } else {
        setInfo(res.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Second confirmation failed');
    } finally {
      setBusy(false);
    }
  };

  if (!cart || cart.items.length === 0) {
    return (
      <div className="rounded-3xl border border-[#E8E0D5] bg-white p-12 text-center shadow-xs">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[#FAF7F2] text-[#D95D24]">
          <ShoppingBag className="h-7 w-7" aria-hidden="true" />
        </div>
        <h1 className="mt-4 font-display text-2xl font-bold text-[#1E1A16]">Your cart is empty</h1>
        <p className="mt-1 text-sm text-[#665C52]">
          Ask Genie Chat for safe recommendations or browse a restaurant menu to add dishes.
        </p>
        <button
          type="button"
          onClick={onBrowse}
          className="mt-5 rounded-full bg-[#D95D24] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#B54718] transition-colors"
        >
          Browse restaurants
        </button>
      </div>
    );
  }

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="lg:col-span-2 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="font-display text-2xl font-bold text-[#1E1A16]">Cart & Safety Re-Check</h1>
            <p className="text-sm text-[#665C52]">
              Every item is re-validated against your active diet, allergen, and restaurant open status.
            </p>
          </div>
          <button
            type="button"
            onClick={handleClear}
            disabled={busy}
            className="text-xs font-semibold text-red-700 hover:underline"
          >
            Clear cart
          </button>
        </div>

        {error && (
          <div className="rounded-2xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-800">
            {error}
          </div>
        )}

        {(cart.has_closed_restaurant || cart.has_constraint_violations || cart.has_mixed_restaurants) && (
          <div className="rounded-2xl border border-red-300 bg-red-50 p-4 text-xs text-red-900 space-y-1.5">
            <div className="flex items-center gap-2 font-bold text-sm">
              <ShieldAlert className="h-4 w-4" aria-hidden="true" />
              Checkout Blocked
            </div>
            {cart.has_closed_restaurant && (
              <p>One or more items belong to a closed restaurant and cannot be ordered.</p>
            )}
            {cart.has_mixed_restaurants && (
              <p>Your cart has dishes from multiple restaurants. Keep items from one restaurant per order.</p>
            )}
            {cart.violations_summary.map((v, i) => (
              <p key={i}>• {v}</p>
            ))}
          </div>
        )}

        <div className="space-y-3">
          {cart.items.map((item) => (
            <article
              key={item.id}
              className={`rounded-2xl border bg-white p-4 shadow-xs ${
                item.constraint_violations.length > 0 || !item.restaurant_is_open
                  ? 'border-red-300 bg-red-50/30'
                  : 'border-[#E8E0D5]'
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5 mb-1">
                    <VegTypeBadge vegType={item.veg_type} />
                    {item.jain_friendly && <JainBadge />}
                    <span className="rounded-md bg-[#FAF7F2] border border-[#E8E0D5] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#665C52]">
                      {item.dish_id}
                    </span>
                    {!item.restaurant_is_open && (
                      <span className="rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-semibold text-red-800">
                        Restaurant Closed
                      </span>
                    )}
                  </div>
                  <h2 className="font-bold text-[#1E1A16]">{item.dish_name}</h2>
                  <p className="text-xs text-[#665C52]">
                    {item.restaurant_name} ({item.restaurant_id}) · {item.restaurant_city} · ₹{item.unit_price} each
                  </p>
                  <div className="mt-2">
                    <AllergenTags allergens={item.allergens} showDisclaimer={item.allergens.length === 0} />
                  </div>
                  {item.constraint_violations.length > 0 && (
                    <div className="mt-2 text-xs font-semibold text-red-700">
                      {item.constraint_violations.join(' · ')}
                    </div>
                  )}
                </div>

                <div className="flex flex-col items-end gap-2">
                  <div className="text-base font-bold text-[#1E1A16]">₹{item.line_total}</div>
                  <div className="inline-flex items-center gap-1.5 rounded-full border border-[#DDD4C7] bg-[#FAF7F2] p-1">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleQty(item.id, item.quantity - 1)}
                      className="flex h-6 w-6 items-center justify-center rounded-full hover:bg-white text-[#1E1A16]"
                      aria-label={`Decrease quantity of ${item.dish_name}`}
                    >
                      <Minus className="h-3.5 w-3.5" />
                    </button>
                    <span className="min-w-6 text-center text-xs font-bold">{item.quantity}</span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleQty(item.id, item.quantity + 1)}
                      className="flex h-6 w-6 items-center justify-center rounded-full hover:bg-white text-[#1E1A16]"
                      aria-label={`Increase quantity of ${item.dish_name}`}
                    >
                      <Plus className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleQty(item.id, 0)}
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-[#665C52] hover:text-red-700"
                  >
                    <Trash2 className="h-3 w-3" />
                    Remove
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      </div>

      {/* Order summary & confirmation box */}
      <aside className="space-y-4">
        <div className="rounded-2xl border border-[#E8E0D5] bg-white p-5 shadow-xs space-y-4 sticky top-24">
          <h2 className="font-display text-xl font-bold text-[#1E1A16]">Order Summary</h2>

          <div className="space-y-2 text-sm">
            <div className="flex justify-between text-[#665C52]">
              <span>Items subtotal ({cart.total_quantity})</span>
              <span className="font-semibold text-[#1E1A16]">₹{cart.items_subtotal}</span>
            </div>
            <div className="flex justify-between text-[#665C52]">
              <span>Delivery fee (demo)</span>
              <span className="font-semibold text-[#1E1A16]">₹{cart.delivery_fee}</span>
            </div>
            <div className="border-t border-[#E8E0D5] pt-2 flex justify-between text-base font-bold text-[#1E1A16]">
              <span>Total</span>
              <span>₹{cart.total_inr}</span>
            </div>
          </div>

          <div className="rounded-xl bg-[#FAF7F2] border border-[#E8E0D5] p-3 text-xs text-[#665C52] space-y-1">
            <div className="flex items-center gap-1.5 font-semibold text-[#1E1A16]">
              <Clock className="h-3.5 w-3.5 text-[#D95D24]" aria-hidden="true" />
              Prep time: ~{cart.max_prep_minutes} min
            </div>
            <p>{cart.delivery_eta_note}</p>
          </div>

          {cart.requires_second_confirmation && (
            <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950 flex gap-2">
              <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
              <span>
                Total exceeds <strong>₹2,000</strong>. Renewed (second) explicit confirmation is enforced before creating this order.
              </span>
            </div>
          )}

          {cart.exceeds_profile_budget && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              Total ₹{cart.total_inr} exceeds your profile budget of ₹{cart.profile_budget}.
            </div>
          )}

          {/* Step 0: Review & validate */}
          {!preview && (
            <button
              type="button"
              disabled={busy}
              onClick={handlePreview}
              className="w-full rounded-full bg-[#1E1A16] py-3 text-sm font-semibold text-white hover:bg-[#D95D24] transition-colors disabled:opacity-50"
            >
              {busy ? 'Re-checking safety…' : 'Review & confirm checkout'}
            </button>
          )}

          {/* Step 1: Explicit Confirmation */}
          {preview && !preview.can_checkout && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-900 space-y-1">
              <div className="font-bold">Cannot proceed to checkout</div>
              {preview.blocking_reasons.map((r, i) => (
                <p key={i}>• {r}</p>
              ))}
            </div>
          )}

          {preview && preview.can_checkout && !secondToken && (
            <div className="rounded-xl border border-[#216346]/30 bg-[#E5F3EC] p-4 space-y-3">
              <div className="flex items-center gap-1.5 text-sm font-bold text-[#216346]">
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                Step 1: Confirm Order Details
              </div>
              <p className="text-xs text-[#1E1A16]">{preview.confirmation_prompt}</p>
              <button
                type="button"
                disabled={busy}
                onClick={handleConfirmStep1}
                className="w-full rounded-full bg-[#216346] py-2.5 text-sm font-semibold text-white hover:bg-[#194C35] transition-colors disabled:opacity-50"
              >
                {busy ? 'Submitting…' : `Yes, confirm ₹${preview.cart.total_inr} order`}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => setPreview(null)}
                className="w-full rounded-full border border-[#216346]/30 bg-white py-2 text-xs font-semibold text-[#1E1A16]"
              >
                Cancel
              </button>
            </div>
          )}

          {/* Step 2: Second Confirmation above ₹2,000 */}
          {secondToken && preview && (
            <div className="rounded-xl border-2 border-amber-500 bg-amber-50 p-4 space-y-3">
              <div className="flex items-center gap-1.5 text-sm font-bold text-amber-950">
                <CheckCircle2 className="h-4 w-4 text-amber-700" aria-hidden="true" />
                Step 2: Final Confirmation (&gt; ₹2,000)
              </div>
              <p className="text-xs text-amber-950">
                {info ||
                  `Please confirm a second time that you want to place this ₹${preview.cart.total_inr} demo order from ${preview.cart.items[0].restaurant_name}.`}
              </p>
              <button
                type="button"
                disabled={busy}
                onClick={handleConfirmStep2}
                className="w-full rounded-full bg-[#D95D24] py-2.5 text-sm font-semibold text-white hover:bg-[#B54718] transition-colors disabled:opacity-50"
              >
                {busy ? 'Confirming…' : `Confirm again & place ₹${preview.cart.total_inr} order`}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setPreview(null);
                  setSecondToken(null);
                }}
                className="w-full rounded-full border border-amber-400 bg-white py-2 text-xs font-semibold text-amber-950"
              >
                Cancel order
              </button>
            </div>
          )}

          <p className="text-[11px] text-[#665C52] leading-snug">
            Demo mode: placing an order persists a record in SQLite and does not process payments or dispatch a live delivery partner.
          </p>
        </div>
      </aside>
    </div>
  );
}

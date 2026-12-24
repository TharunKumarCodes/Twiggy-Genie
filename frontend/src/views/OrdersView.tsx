import { CheckCircle2, Clock, PackageCheck } from 'lucide-react';
import type { Order } from '../types';

interface OrdersViewProps {
  orders: Order[];
  onBrowse: () => void;
}

export function OrdersView({ orders, onBrowse }: OrdersViewProps) {
  if (orders.length === 0) {
    return (
      <div className="rounded-3xl border border-[#E8E0D5] bg-white p-12 text-center shadow-xs">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[#FAF7F2] text-[#216346]">
          <PackageCheck className="h-7 w-7" aria-hidden="true" />
        </div>
        <h1 className="mt-4 font-display text-2xl font-bold text-[#1E1A16]">No orders yet</h1>
        <p className="mt-1 text-sm text-[#665C52]">
          Orders only appear here after you explicitly confirm checkout.
        </p>
        <button
          type="button"
          onClick={onBrowse}
          className="mt-5 rounded-full bg-[#1E1A16] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#D95D24] transition-colors"
        >
          Explore menu
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-2xl font-bold text-[#1E1A16]">Order Status</h1>
        <p className="text-sm text-[#665C52]">
          Confirmed demo orders stored in SQLite. No fabricated live tracking map or travel ETA is shown.
        </p>
      </div>

      <div className="space-y-4">
        {orders.map((order) => (
          <article
            key={order.id}
            className="rounded-2xl border border-[#E8E0D5] bg-white p-5 shadow-xs space-y-4"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-bold text-[#1E1A16] bg-[#FAF7F2] border border-[#E8E0D5] rounded-md px-2 py-0.5">
                    {order.id}
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-full bg-[#E5F3EC] px-2.5 py-0.5 text-xs font-semibold text-[#216346]">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Confirmed (Demo)
                  </span>
                  {order.second_confirmed && (
                    <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-900">
                      Double-confirmed (&gt; ₹2,000)
                    </span>
                  )}
                </div>
                <h2 className="mt-2 font-display text-lg font-bold text-[#1E1A16]">
                  {order.restaurant_name} ({order.restaurant_id}) · {order.city}
                </h2>
                <p className="text-xs text-[#665C52]">
                  Placed {new Date(order.created_at).toLocaleString()}
                </p>
              </div>

              <div className="text-right">
                <div className="text-xl font-bold text-[#1E1A16]">₹{order.total_inr}</div>
                <div className="text-[11px] text-[#665C52]">
                  Subtotal ₹{order.items_subtotal} · Fee ₹{order.delivery_fee}
                </div>
              </div>
            </div>

            <div className="border-t border-[#F0EAE0] pt-3 space-y-1.5">
              {order.items.map((item, idx) => (
                <div key={idx} className="flex items-center justify-between text-sm">
                  <span className="text-[#1E1A16]">
                    <span className="font-semibold">{item.quantity} ×</span> {item.dish_name}{' '}
                    <span className="font-mono text-[11px] text-[#665C52]">({item.dish_id})</span>
                  </span>
                  <span className="font-medium text-[#1E1A16]">₹{item.line_total}</span>
                </div>
              ))}
            </div>

            <div className="rounded-xl bg-[#FAF7F2] border border-[#E8E0D5] px-3.5 py-2.5 text-xs text-[#665C52] flex items-start gap-2">
              <Clock className="h-4 w-4 text-[#D95D24] shrink-0 mt-0.5" aria-hidden="true" />
              <div>
                <span className="font-semibold text-[#1E1A16]">
                  Preparation time: ~{order.max_prep_minutes} min.
                </span>{' '}
                {order.delivery_eta_note}
              </div>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}

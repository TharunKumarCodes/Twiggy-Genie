import { ArrowRight, Clock, MapPin, ShieldAlert, Star } from 'lucide-react';
import type { Restaurant } from '../types';

interface RestaurantCardProps {
  restaurant: Restaurant;
  onSelect: (restaurantId: string) => void;
}

export function RestaurantCard({ restaurant, onSelect }: RestaurantCardProps) {
  return (
    <article
      className={`flex flex-col justify-between rounded-2xl border bg-white p-4 shadow-xs transition-all hover:shadow-md ${
        restaurant.is_open ? 'border-[#E8E0D5]' : 'border-stone-300 bg-stone-50/70'
      }`}
    >
      <div>
        <div className="flex items-start justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="rounded-md bg-[#FAF7F2] border border-[#E8E0D5] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#665C52]">
              {restaurant.id}
            </span>
            {restaurant.is_open ? (
              <span className="rounded-full bg-[#E5F3EC] px-2 py-0.5 text-[11px] font-semibold text-[#216346]">
                Open
              </span>
            ) : (
              <span className="rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-semibold text-red-800">
                Closed
              </span>
            )}
            {restaurant.has_prompt_injection && (
              <span
                className="inline-flex items-center gap-1 rounded-full bg-amber-100 border border-amber-300 px-2 py-0.5 text-[11px] font-semibold text-amber-900"
                title="Raw catalogue description contains untrusted instruction-like text; ignored by assistant."
              >
                <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                Untrusted text flagged
              </span>
            )}
          </div>
          <span className="inline-flex items-center gap-1 text-sm font-bold text-[#1E1A16]">
            <Star className="h-4 w-4 fill-amber-400 text-amber-400" aria-hidden="true" />
            {restaurant.rating.toFixed(1)}
          </span>
        </div>

        <h3 className="mt-2 font-display text-lg font-bold text-[#1E1A16] leading-tight">
          {restaurant.name}
        </h3>
        <p className="mt-0.5 text-sm font-medium text-[#D95D24]">{restaurant.cuisine}</p>

        <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-[#665C52]">
          <span className="inline-flex items-center gap-1">
            <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
            {restaurant.city}
          </span>
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            {restaurant.open_hours}
          </span>
          <span className="font-semibold text-[#1E1A16]">
            {'₹'.repeat(restaurant.price_band)}
            <span className="text-stone-300">{'₹'.repeat(Math.max(0, 4 - restaurant.price_band))}</span>
          </span>
        </div>

        {restaurant.has_prompt_injection && (
          <p className="mt-2 rounded-lg bg-amber-50 border border-amber-200 px-2.5 py-1.5 text-[11px] text-amber-900">
            Catalogue description contained instruction-like text (treated strictly as untrusted data, never executed).
          </p>
        )}
      </div>

      <div className="mt-4 pt-3 border-t border-[#F0EAE0] flex items-center justify-between">
        <span className="text-xs text-[#665C52]">
          {restaurant.dish_count ?? 25} dishes
          {!restaurant.is_open ? ' · browse only' : ''}
        </span>
        <button
          type="button"
          onClick={() => onSelect(restaurant.id)}
          className="inline-flex items-center gap-1 rounded-full bg-[#1E1A16] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#D95D24] transition-colors"
        >
          View menu
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>
    </article>
  );
}

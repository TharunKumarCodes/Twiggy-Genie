import { Clock, Plus, Star } from 'lucide-react';
import type { Dish, ScoreBreakdown } from '../types';
import { AllergenTags, JainBadge, SpiceIndicator, VegTypeBadge } from './SafetyBadge';

interface DishCardProps {
  dish: Dish;
  onAdd: (dishId: string, quantity?: number) => void;
  quantity?: number;
  reasons?: string[];
  score?: ScoreBreakdown;
  warnings?: string[];
  disabledReason?: string;
  adding?: boolean;
  onOpenRestaurant?: (restaurantId: string) => void;
}

export function DishCard({
  dish,
  onAdd,
  quantity = 1,
  reasons,
  score,
  warnings,
  disabledReason,
  adding,
  onOpenRestaurant,
}: DishCardProps) {
  const closed = dish.restaurant_is_open === false;
  const blocked = Boolean(disabledReason) || closed;

  return (
    <article className="flex flex-col justify-between rounded-2xl border border-[#E8E0D5] bg-white p-4 shadow-xs transition-shadow hover:shadow-sm">
      <div>
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-1.5 mb-1">
              <VegTypeBadge vegType={dish.veg_type} />
              {dish.jain_friendly && <JainBadge />}
              <SpiceIndicator level={dish.spice_level} />
              <span className="rounded-md bg-[#FAF7F2] border border-[#E8E0D5] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#665C52]">
                {dish.id}
              </span>
            </div>
            <h3 className="text-base font-bold text-[#1E1A16] leading-snug">{dish.name}</h3>
            {dish.restaurant_name && (
              <div className="mt-0.5 text-xs text-[#665C52]">
                {onOpenRestaurant ? (
                  <button
                    type="button"
                    onClick={() => onOpenRestaurant(dish.restaurant_id)}
                    className="hover:text-[#D95D24] hover:underline font-medium"
                  >
                    {dish.restaurant_name} ({dish.restaurant_id})
                  </button>
                ) : (
                  <span>
                    {dish.restaurant_name} ({dish.restaurant_id})
                  </span>
                )}
                {dish.restaurant_cuisine ? ` · ${dish.restaurant_cuisine}` : ''}
              </div>
            )}
          </div>

          <div className="text-right shrink-0">
            <div className="text-base font-bold text-[#1E1A16]">₹{dish.price}</div>
            {quantity > 1 && (
              <div className="text-[11px] font-semibold text-[#D95D24]">
                × {quantity} = ₹{dish.price * quantity}
              </div>
            )}
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-[#665C52]">
          <span className="inline-flex items-center gap-1 font-medium text-[#1E1A16]">
            <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" aria-hidden="true" />
            {dish.rating.toFixed(1)}
          </span>
          <span className="inline-flex items-center gap-1" title="Preparation time only; delivery travel ETA unavailable">
            <Clock className="h-3.5 w-3.5 text-[#665C52]" aria-hidden="true" />
            {dish.prep_minutes} min prep
          </span>
          {score && (
            <span
              className="rounded-full bg-[#FDECE3] px-2 py-0.5 text-[11px] font-semibold text-[#B54718]"
              title={`Relevance ${Math.round(score.relevance * 100)}%, Dish ${Math.round(score.dish_rating * 100)}%, Rest ${Math.round(score.restaurant_rating * 100)}%, Budget ${Math.round(score.budget_fit * 100)}%, Spice ${Math.round(score.spice_fit * 100)}%`}
            >
              Score {Math.round(score.total_score * 100)}
            </span>
          )}
        </div>

        <div className="mt-3">
          <AllergenTags allergens={dish.allergens} showDisclaimer={dish.allergens.length === 0} />
        </div>

        {reasons && reasons.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1">
            {reasons.map((r, i) => (
              <span
                key={i}
                className="rounded-md bg-[#E5F3EC] px-2 py-0.5 text-[11px] font-medium text-[#216346]"
              >
                {r}
              </span>
            ))}
          </div>
        )}

        {warnings && warnings.some((w) => !w.startsWith('No allergen listed')) && (
          <div className="mt-2 space-y-1">
            {warnings
              .filter((w) => !w.startsWith('No allergen listed'))
              .map((w, i) => (
                <p key={i} className="text-[11px] font-medium text-amber-800 bg-amber-50 rounded-lg px-2 py-1">
                  {w}
                </p>
              ))}
          </div>
        )}
      </div>

      <div className="mt-4 pt-3 border-t border-[#F0EAE0] flex items-center justify-between gap-2">
        {blocked ? (
          <span className="text-xs font-semibold text-red-700">
            {disabledReason || 'Restaurant is closed'}
          </span>
        ) : (
          <span className="text-[11px] text-[#665C52]">
            Travel ETA unavailable
          </span>
        )}
        <button
          type="button"
          disabled={blocked || adding}
          onClick={() => onAdd(dish.id, quantity)}
          className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
            blocked
              ? 'cursor-not-allowed bg-stone-200 text-stone-500'
              : 'bg-[#D95D24] text-white hover:bg-[#B54718]'
          }`}
        >
          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
          {adding ? 'Adding…' : quantity > 1 ? `Add ${quantity}` : 'Add to cart'}
        </button>
      </div>
    </article>
  );
}

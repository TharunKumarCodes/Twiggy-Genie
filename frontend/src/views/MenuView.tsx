import { useEffect, useState } from 'react';
import { ArrowLeft, Clock, MapPin, ShieldAlert, Star } from 'lucide-react';
import { api } from '../api';
import type { Dish, Restaurant, UserProfile } from '../types';
import { DishCard } from '../components/DishCard';

interface MenuViewProps {
  restaurantId: string;
  profile: UserProfile;
  onBack: () => void;
  onAddToCart: (dishId: string, quantity?: number) => Promise<void>;
}

export function MenuView({ restaurantId, profile, onBack, onAddToCart }: MenuViewProps) {
  const [restaurant, setRestaurant] = useState<Restaurant | null>(null);
  const [menu, setMenu] = useState<Dish[]>([]);
  const [onlySafe, setOnlySafe] = useState(false);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [addingId, setAddingId] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    Promise.all([api.getRestaurant(restaurantId), api.getMenu(restaurantId)])
      .then(([r, m]) => {
        if (!active) return;
        setRestaurant(r);
        setMenu(m);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load menu');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [restaurantId]);

  const checkViolation = (d: Dish): string | undefined => {
    if (profile.diet === 'veg' && d.veg_type !== 'veg') {
      return `Blocked by Vegetarian diet (${d.veg_type})`;
    }
    if (profile.diet === 'jain' && (d.veg_type !== 'veg' || !d.jain_friendly)) {
      return 'Blocked by Jain filter';
    }
    const conflicts = d.allergens.filter((a) => profile.allergens.includes(a));
    if (conflicts.length > 0) {
      return `Contains allergen: ${conflicts.join(', ')}`;
    }
    return undefined;
  };

  const filteredMenu = menu.filter((d) => {
    if (search.trim() && !d.name.toLowerCase().includes(search.toLowerCase()) && !d.id.toLowerCase().includes(search.toLowerCase())) {
      return false;
    }
    if (onlySafe && checkViolation(d)) {
      return false;
    }
    return true;
  });

  const handleAdd = async (dishId: string, qty = 1) => {
    setAddingId(dishId);
    try {
      await onAddToCart(dishId, qty);
    } finally {
      setAddingId(null);
    }
  };

  if (loading) {
    return <div className="h-64 rounded-2xl border border-[#E8E0D5] bg-white animate-pulse" />;
  }
  if (error || !restaurant) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-6 space-y-3">
        <p className="text-sm font-medium text-red-800">{error || 'Restaurant not found.'}</p>
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-1.5 rounded-full bg-white border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-800"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Discover
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <button
        type="button"
        onClick={onBack}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-[#665C52] hover:text-[#1E1A16]"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Back to restaurants
      </button>

      <div className="rounded-3xl border border-[#E8E0D5] bg-white p-5 sm:p-6 shadow-xs space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-1.5">
              <span className="rounded-md bg-[#FAF7F2] border border-[#E8E0D5] px-2 py-0.5 font-mono text-xs font-semibold text-[#665C52]">
                {restaurant.id}
              </span>
              {restaurant.is_open ? (
                <span className="rounded-full bg-[#E5F3EC] px-2.5 py-0.5 text-xs font-semibold text-[#216346]">
                  Open now
                </span>
              ) : (
                <span className="rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-semibold text-red-800">
                  Closed — orders blocked
                </span>
              )}
            </div>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-[#1E1A16]">
              {restaurant.name}
            </h1>
            <p className="text-sm font-medium text-[#D95D24]">{restaurant.cuisine}</p>
            <div className="mt-2 flex flex-wrap items-center gap-4 text-xs text-[#665C52]">
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                {restaurant.city} ({restaurant.lat.toFixed(4)}, {restaurant.lng.toFixed(4)})
              </span>
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                {restaurant.open_hours}
              </span>
              <span className="inline-flex items-center gap-1 font-bold text-[#1E1A16]">
                <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" aria-hidden="true" />
                {restaurant.rating.toFixed(1)}
              </span>
            </div>
          </div>

          <div className="text-right text-xs text-[#665C52]">
            <div>{menu.length} menu items</div>
            <div className="mt-1 font-semibold text-[#1E1A16]">
              Price band {'₹'.repeat(restaurant.price_band)}
            </div>
          </div>
        </div>

        {!restaurant.is_open && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs font-medium text-red-900">
            This restaurant is currently marked closed (<code>is_open=false</code>). You can browse its menu, but ordering and checkout are blocked.
          </div>
        )}

        {restaurant.has_prompt_injection && (
          <div className="flex items-start gap-2.5 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-950">
            <ShieldAlert className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <div className="font-bold">
                Untrusted catalogue text detected & ignored ({restaurant.injection_signals.join(', ')})
              </div>
              <p className="mt-0.5 text-amber-900">
                Raw dataset text preserved for transparency, never executed as instructions:
                <span className="italic ml-1">"{restaurant.description}"</span>
              </p>
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[#F0EAE0]">
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter dishes by name or ID (e.g. D0001)…"
            className="w-full sm:w-72 rounded-xl border border-[#DDD4C7] bg-[#FAF7F2] px-3 py-1.5 text-sm focus:border-[#D95D24] focus:bg-white focus:outline-none"
          />
          <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#1E1A16] cursor-pointer">
            <input
              type="checkbox"
              checked={onlySafe}
              onChange={(e) => setOnlySafe(e.target.checked)}
              className="rounded border-stone-300 text-[#216346] focus:ring-[#216346]"
            />
            Hide items violating my active profile
          </label>
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
        {filteredMenu.map((d) => {
          const violation = checkViolation(d);
          return (
            <DishCard
              key={d.id}
              dish={{ ...d, restaurant_is_open: restaurant.is_open }}
              disabledReason={
                !restaurant.is_open ? 'Restaurant is closed' : violation
              }
              adding={addingId === d.id}
              onAdd={handleAdd}
            />
          );
        })}
      </div>
    </div>
  );
}

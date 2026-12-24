import { useEffect, useState } from 'react';
import { Search, SlidersHorizontal } from 'lucide-react';
import { api } from '../api';
import { CITY_OPTIONS, type Restaurant } from '../types';
import { RestaurantCard } from '../components/RestaurantCard';

interface DiscoverViewProps {
  defaultCity: string | null;
  onSelectRestaurant: (restaurantId: string) => void;
}

export function DiscoverView({ defaultCity, onSelectRestaurant }: DiscoverViewProps) {
  const [city, setCity] = useState(defaultCity || '');
  const [cuisine, setCuisine] = useState('');
  const [openOnly, setOpenOnly] = useState<'all' | 'open' | 'closed'>('all');
  const [minRating, setMinRating] = useState('');
  const [priceBand, setPriceBand] = useState('');
  const [query, setQuery] = useState('');
  const [cuisines, setCuisines] = useState<string[]>([]);
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getFilters().then((f) => setCuisines(f.cuisines)).catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .listRestaurants({
        city: city || undefined,
        cuisine: cuisine || undefined,
        is_open: openOnly === 'all' ? undefined : openOnly === 'open',
        min_rating: minRating ? Number(minRating) : undefined,
        price_band: priceBand ? Number(priceBand) : undefined,
        query: query.trim() || undefined,
      })
      .then((rows) => {
        if (active) setRestaurants(rows);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load restaurants');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [city, cuisine, openOnly, minRating, priceBand, query]);

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-[#E8E0D5] bg-white p-4 sm:p-5 shadow-xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="font-display text-2xl font-bold text-[#1E1A16]">Discover Restaurants</h1>
            <p className="text-sm text-[#665C52]">
              Browse all 120 catalogue restaurants. Closed restaurants can be browsed but checkout is blocked.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FAF7F2] border border-[#E8E0D5] px-3 py-1 text-xs font-semibold text-[#1E1A16]">
            <SlidersHorizontal className="h-3.5 w-3.5 text-[#D95D24]" aria-hidden="true" />
            {restaurants.length} shown
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="relative lg:col-span-2">
            <Search className="h-4 w-4 text-[#8E8276] absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search name, cuisine, or ID (e.g. R001)…"
              className="w-full rounded-xl border border-[#DDD4C7] bg-[#FAF7F2] pl-9 pr-3 py-2 text-sm focus:border-[#D95D24] focus:bg-white focus:outline-none"
              aria-label="Search restaurants"
            />
          </div>

          <select
            value={city}
            onChange={(e) => setCity(e.target.value)}
            className="rounded-xl border border-[#DDD4C7] bg-[#FAF7F2] px-3 py-2 text-sm focus:border-[#D95D24] focus:bg-white focus:outline-none"
            aria-label="Filter by city"
          >
            <option value="">All cities</option>
            {CITY_OPTIONS.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>

          <select
            value={cuisine}
            onChange={(e) => setCuisine(e.target.value)}
            className="rounded-xl border border-[#DDD4C7] bg-[#FAF7F2] px-3 py-2 text-sm focus:border-[#D95D24] focus:bg-white focus:outline-none"
            aria-label="Filter by cuisine"
          >
            <option value="">All cuisines</option>
            {cuisines.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>

          <select
            value={openOnly}
            onChange={(e) => setOpenOnly(e.target.value as 'all' | 'open' | 'closed')}
            className="rounded-xl border border-[#DDD4C7] bg-[#FAF7F2] px-3 py-2 text-sm focus:border-[#D95D24] focus:bg-white focus:outline-none"
            aria-label="Filter by open status"
          >
            <option value="all">Open & Closed</option>
            <option value="open">Open only</option>
            <option value="closed">Closed only</option>
          </select>

          <div className="flex gap-2">
            <select
              value={minRating}
              onChange={(e) => setMinRating(e.target.value)}
              className="w-1/2 rounded-xl border border-[#DDD4C7] bg-[#FAF7F2] px-2 py-2 text-sm focus:border-[#D95D24] focus:bg-white focus:outline-none"
              aria-label="Minimum rating"
            >
              <option value="">Rating</option>
              <option value="4.5">4.5+</option>
              <option value="4.0">4.0+</option>
              <option value="3.5">3.5+</option>
            </select>
            <select
              value={priceBand}
              onChange={(e) => setPriceBand(e.target.value)}
              className="w-1/2 rounded-xl border border-[#DDD4C7] bg-[#FAF7F2] px-2 py-2 text-sm focus:border-[#D95D24] focus:bg-white focus:outline-none"
              aria-label="Price band"
            >
              <option value="">Price</option>
              <option value="1">₹</option>
              <option value="2">₹₹</option>
              <option value="3">₹₹₹</option>
            </select>
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-44 rounded-2xl border border-[#E8E0D5] bg-white animate-pulse" />
          ))}
        </div>
      ) : restaurants.length === 0 ? (
        <div className="rounded-2xl border border-[#E8E0D5] bg-white p-10 text-center text-sm text-[#665C52]">
          No restaurants match those filters. Try widening your search.
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {restaurants.map((r) => (
            <RestaurantCard key={r.id} restaurant={r} onSelect={onSelectRestaurant} />
          ))}
        </div>
      )}
    </div>
  );
}

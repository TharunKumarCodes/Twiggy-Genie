import { useState } from 'react';
import { ChevronDown, ChevronUp, MapPin, ShieldAlert, Utensils } from 'lucide-react';
import { ALLERGEN_OPTIONS, CITY_OPTIONS, type DietType, type UserProfile } from '../types';

interface ProfileBarProps {
  profile: UserProfile;
  onChange: (next: UserProfile) => void;
}

export function ProfileBar({ profile, onChange }: ProfileBarProps) {
  const [expanded, setExpanded] = useState(false);

  const toggleAllergen = (id: string) => {
    const exists = profile.allergens.includes(id);
    const allergens = exists
      ? profile.allergens.filter((a) => a !== id)
      : [...profile.allergens, id];
    onChange({ ...profile, allergens });
  };

  return (
    <section
      className="rounded-2xl border border-[#E8E0D5] bg-white shadow-xs"
      aria-label="Active dietary and allergen profile"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="flex flex-wrap items-center gap-2 text-xs sm:text-sm">
          <span className="font-semibold text-[#1E1A16]">Active Profile:</span>

          <span className="inline-flex items-center gap-1 rounded-full bg-[#FAF7F2] border border-[#E8E0D5] px-2.5 py-1 text-xs font-medium text-[#1E1A16]">
            <MapPin className="h-3.5 w-3.5 text-[#D95D24]" aria-hidden="true" />
            {profile.city || 'No city selected'}
          </span>

          <span className="inline-flex items-center gap-1 rounded-full bg-[#E5F3EC] px-2.5 py-1 text-xs font-semibold text-[#216346] capitalize">
            <Utensils className="h-3.5 w-3.5" aria-hidden="true" />
            {profile.diet === 'nonveg' ? 'Non-Veg' : profile.diet}
          </span>

          {profile.allergens.length > 0 ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-red-50 border border-red-200 px-2.5 py-1 text-xs font-semibold text-red-800">
              <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
              Avoid: {profile.allergens.map((a) => a.replace('_', ' ')).join(', ')}
            </span>
          ) : (
            <span className="rounded-full bg-stone-100 px-2.5 py-1 text-xs text-stone-600">
              No allergens declared
            </span>
          )}

          {profile.budget ? (
            <span className="rounded-full bg-[#FDECE3] px-2.5 py-1 text-xs font-semibold text-[#B54718]">
              Budget: ₹{profile.budget}
            </span>
          ) : null}
        </div>

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="inline-flex items-center gap-1 rounded-full border border-[#E8E0D5] bg-[#FAF7F2] px-3 py-1.5 text-xs font-semibold text-[#1E1A16] hover:bg-[#EFE8DE] transition-colors"
          aria-expanded={expanded}
        >
          Edit profile
          {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>
      </div>

      {expanded && (
        <div className="border-t border-[#E8E0D5] px-4 py-4 grid gap-4 md:grid-cols-4 bg-[#FCFBF8] rounded-b-2xl">
          <div>
            <label htmlFor="profile-city" className="block text-xs font-semibold text-[#665C52] mb-1.5">
              City
            </label>
            <select
              id="profile-city"
              value={profile.city || ''}
              onChange={(e) => onChange({ ...profile, city: e.target.value || null })}
              className="w-full rounded-xl border border-[#DDD4C7] bg-white px-3 py-2 text-sm text-[#1E1A16] focus:border-[#D95D24] focus:outline-none"
            >
              <option value="">Not set (ask me)</option>
              {CITY_OPTIONS.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="profile-diet" className="block text-xs font-semibold text-[#665C52] mb-1.5">
              Diet (hard filter)
            </label>
            <select
              id="profile-diet"
              value={profile.diet}
              onChange={(e) => onChange({ ...profile, diet: e.target.value as DietType })}
              className="w-full rounded-xl border border-[#DDD4C7] bg-white px-3 py-2 text-sm text-[#1E1A16] focus:border-[#D95D24] focus:outline-none"
            >
              <option value="veg">Vegetarian (excludes egg & non-veg)</option>
              <option value="jain">Jain (jain_friendly=true only)</option>
              <option value="nonveg">Non-Veg (all types allowed)</option>
            </select>
          </div>

          <div>
            <label htmlFor="profile-budget" className="block text-xs font-semibold text-[#665C52] mb-1.5">
              Profile budget (optional ₹)
            </label>
            <input
              id="profile-budget"
              type="number"
              min={50}
              step={50}
              placeholder="e.g. 400"
              value={profile.budget ?? ''}
              onChange={(e) => {
                const raw = e.target.value;
                onChange({ ...profile, budget: raw ? Math.max(1, Number(raw)) : null });
              }}
              className="w-full rounded-xl border border-[#DDD4C7] bg-white px-3 py-2 text-sm text-[#1E1A16] focus:border-[#D95D24] focus:outline-none"
            />
          </div>

          <div>
            <span className="block text-xs font-semibold text-[#665C52] mb-1.5">
              Allergens (hard exclusion)
            </span>
            <div className="flex flex-wrap gap-1.5">
              {ALLERGEN_OPTIONS.map((a) => {
                const active = profile.allergens.includes(a.id);
                return (
                  <button
                    key={a.id}
                    type="button"
                    onClick={() => toggleAllergen(a.id)}
                    className={`rounded-full px-2.5 py-1 text-xs font-medium border transition-colors ${
                      active
                        ? 'border-red-600 bg-red-600 text-white'
                        : 'border-[#DDD4C7] bg-white text-[#665C52] hover:border-red-300 hover:text-red-700'
                    }`}
                    aria-pressed={active}
                  >
                    {a.label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}

import { Flame, Leaf, ShieldAlert, ShieldCheck, ShieldQuestion } from 'lucide-react';

export function VegTypeBadge({ vegType }: { vegType: 'veg' | 'egg' | 'nonveg' }) {
  if (vegType === 'veg') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-700/25 bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
        <span className="h-2 w-2 rounded-full bg-emerald-600" aria-hidden="true" />
        Veg
      </span>
    );
  }
  if (vegType === 'egg') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-amber-700/25 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
        <span className="h-2 w-2 rounded-full bg-amber-600" aria-hidden="true" />
        Egg
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-rose-700/25 bg-rose-50 px-2 py-0.5 text-[11px] font-semibold text-rose-800">
      <span className="h-2 w-2 rounded-full bg-rose-600" aria-hidden="true" />
      Non-Veg
    </span>
  );
}

export function JainBadge() {
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-teal-700/25 bg-teal-50 px-2 py-0.5 text-[11px] font-semibold text-teal-800">
      <Leaf className="h-3 w-3" aria-hidden="true" />
      Jain
    </span>
  );
}

export function SpiceIndicator({ level }: { level: number }) {
  const filled = Math.max(0, Math.min(5, level));
  return (
    <span
      className="inline-flex items-center gap-0.5 rounded-full bg-orange-50 px-2 py-0.5 text-[11px] font-medium text-orange-800"
      title={`Spice level ${level} out of 5`}
    >
      <Flame className="h-3 w-3 text-[#D95D24]" aria-hidden="true" />
      <span>{filled}/5</span>
    </span>
  );
}

export function AllergenTags({
  allergens,
  showDisclaimer = false,
}: {
  allergens: string[];
  showDisclaimer?: boolean;
}) {
  if (allergens.length === 0) {
    return (
      <div className="space-y-1">
        <span className="inline-flex items-center gap-1 rounded-full border border-stone-300 bg-stone-50 px-2 py-0.5 text-[11px] font-medium text-stone-700">
          <ShieldQuestion className="h-3 w-3 text-stone-500" aria-hidden="true" />
          No allergen listed
        </span>
        {showDisclaimer && (
          <p className="text-[11px] leading-snug text-stone-500">
            Not a verified allergen-free kitchen or guarantee against cross-contamination.
          </p>
        )}
      </div>
    );
  }
  return (
    <div className="flex flex-wrap gap-1">
      {allergens.map((a) => (
        <span
          key={a}
          className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-800"
        >
          <ShieldAlert className="h-3 w-3" aria-hidden="true" />
          {a.replace('_', ' ')}
        </span>
      ))}
    </div>
  );
}

export function SafeStatusPill({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-[#E5F3EC] px-2.5 py-0.5 text-[11px] font-semibold text-[#216346]">
      <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
      {label}
    </span>
  );
}

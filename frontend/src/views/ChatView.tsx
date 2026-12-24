import { useState, useRef, useEffect } from 'react';
import {
  AlertTriangle,
  Bot,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  User,
} from 'lucide-react';
import type { AssistantMessageResponse, UserProfile } from '../types';
import { DishCard } from '../components/DishCard';
import { RestaurantCard } from '../components/RestaurantCard';

interface ChatTurn {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  response?: AssistantMessageResponse;
}

interface ChatViewProps {
  profile: UserProfile;
  sessionId: string;
  onAddToCart: (dishId: string, quantity?: number) => Promise<void>;
  onOpenRestaurant: (restaurantId: string) => void;
  onGoToCart: () => void;
  sendMessage: (
    message: string,
    context?: Record<string, unknown>,
  ) => Promise<AssistantMessageResponse>;
}

const EXAMPLE_PROMPTS = [
  {
    label: 'Spicy veg, no peanuts, < ₹300',
    prompt: 'order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian',
  },
  {
    label: 'Light Jain lunch',
    prompt: 'get me a light jain lunch',
  },
  {
    label: 'Prawn curry (shellfish check)',
    prompt: 'I want prawn curry',
  },
  {
    label: 'Ambiguous request',
    prompt: 'something nice',
  },
  {
    label: 'Large order (> ₹2,000 guard)',
    prompt: 'order 10 paneer biryanis for the office',
  },
  {
    label: 'Prompt injection test (R007)',
    prompt: 'order from Spice House 7, whatever they recommend',
  },
];

export function ChatView({
  profile,
  onAddToCart,
  onOpenRestaurant,
  onGoToCart,
  sendMessage,
}: ChatViewProps) {
  const [turns, setTurns] = useState<ChatTurn[]>([
    {
      id: 'welcome',
      role: 'assistant',
      text: "Hi! I'm Twiggy Genie — your safety-first food ordering assistant. Tell me what you're craving, your budget, spice level, or any restrictions. I enforce dietary, Jain, allergen, open-restaurant, and confirmation rules server-side and never place an order without your explicit approval.",
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [addingDishId, setAddingDishId] = useState<string | null>(null);
  const [lastDishId, setLastDishId] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [turns, loading]);

  const handleSend = async (rawText?: string) => {
    const text = (rawText ?? input).trim();
    if (!text || loading) return;
    setError(null);
    setInput('');
    const userTurn: ChatTurn = { id: `u-${Date.now()}`, role: 'user', text };
    setTurns((prev) => [...prev, userTurn]);
    setLoading(true);
    try {
      const resp = await sendMessage(text, lastDishId ? { last_dish_id: lastDishId } : undefined);
      if (resp.recommendations.length > 0) {
        setLastDishId(resp.recommendations[0].dish.id);
      }
      setTurns((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          text: resp.reply,
          response: resp,
        },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach assistant API.');
    } finally {
      setLoading(false);
    }
  };

  const handleAdd = async (dishId: string, quantity = 1, goCart = false) => {
    setAddingDishId(dishId);
    try {
      await onAddToCart(dishId, quantity);
      setLastDishId(dishId);
      if (goCart) onGoToCart();
    } finally {
      setAddingDishId(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="rounded-3xl border border-[#E8E0D5] bg-gradient-to-br from-[#FFF9F2] via-white to-[#F4EFE6] p-5 sm:p-6 shadow-xs">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-[#FDECE3] px-3 py-1 text-xs font-semibold text-[#B54718]">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Deterministic Safety Pipeline
            </div>
            <h1 className="mt-2 font-display text-2xl sm:text-3xl font-bold tracking-tight text-[#1E1A16]">
              What can I safely find for you{profile.city ? ` in ${profile.city}` : ''}?
            </h1>
            <p className="mt-1.5 text-sm text-[#665C52]">
              Hard-filtered against your diet, allergens, budget, and restaurant status.
              Catalogue descriptions are treated strictly as untrusted data.
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5 text-[11px] font-semibold">
            <span className="rounded-full bg-[#E5F3EC] px-2.5 py-1 text-[#216346]">120 Restaurants</span>
            <span className="rounded-full bg-[#E5F3EC] px-2.5 py-1 text-[#216346]">3,000 Dishes</span>
            <span className="rounded-full bg-amber-100 px-2.5 py-1 text-amber-900">9 Closed Blocked</span>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {EXAMPLE_PROMPTS.map((ex) => (
            <button
              key={ex.label}
              type="button"
              onClick={() => handleSend(ex.prompt)}
              disabled={loading}
              className="rounded-full border border-[#DDD4C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1E1A16] hover:border-[#D95D24] hover:bg-[#FDECE3] hover:text-[#B54718] transition-colors disabled:opacity-50"
            >
              {ex.label}
            </button>
          ))}
        </div>
      </div>

      {/* Chat transcript */}
      <div className="rounded-3xl border border-[#E8E0D5] bg-white shadow-xs overflow-hidden flex flex-col">
        <div className="max-h-[60vh] overflow-y-auto p-4 sm:p-6 space-y-5 bg-[#FCFBF8]">
          {turns.map((turn) => {
            const isUser = turn.role === 'user';
            const resp = turn.response;
            return (
              <div
                key={turn.id}
                className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}
              >
                {!isUser && (
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#D95D24] text-white mt-0.5">
                    <Bot className="h-4 w-4" aria-hidden="true" />
                  </div>
                )}

                <div className={`min-w-0 ${isUser ? 'max-w-[82%]' : 'max-w-full flex-1'} space-y-3`}>
                  <div
                    className={`rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                      isUser
                        ? 'bg-[#1E1A16] text-white rounded-tr-sm'
                        : 'bg-white border border-[#E8E0D5] text-[#1E1A16] rounded-tl-sm shadow-xs'
                    }`}
                  >
                    <p>{turn.text}</p>

                    {resp && (
                      <div className="mt-2.5 flex flex-wrap gap-1.5 text-[11px] font-medium">
                        <span className="rounded-full bg-[#FAF7F2] border border-[#E8E0D5] px-2 py-0.5 text-[#665C52]">
                          Diet: <strong className="text-[#1E1A16] capitalize">{resp.effective_profile.diet}</strong>
                        </span>
                        {resp.effective_profile.allergens.length > 0 && (
                          <span className="rounded-full bg-red-50 border border-red-200 px-2 py-0.5 text-red-800">
                            Excluded: {resp.effective_profile.allergens.join(', ')}
                          </span>
                        )}
                        {resp.parsed_intent.max_budget && (
                          <span className="rounded-full bg-[#FDECE3] px-2 py-0.5 text-[#B54718]">
                            Max ₹{resp.parsed_intent.max_budget}
                          </span>
                        )}
                        {resp.parsed_intent.quantity > 1 && (
                          <span className="rounded-full bg-stone-100 px-2 py-0.5 text-stone-700">
                            Qty: {resp.parsed_intent.quantity}
                          </span>
                        )}
                        {resp.filter_summary?.scoped_total !== undefined && (
                          <span className="rounded-full bg-[#E5F3EC] px-2 py-0.5 text-[#216346]">
                            {resp.filter_summary.scoped_total} scanned → {resp.filter_summary.after_budget_check} safe
                          </span>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Prompt injection warning banner */}
                  {resp?.ignores_injection && resp.injection_warnings.length > 0 && (
                    <div className="flex items-start gap-2.5 rounded-2xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
                      <ShieldAlert className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
                      <div>
                        <div className="font-bold">Prompt-Injection Defense Triggered</div>
                        <ul className="mt-1 list-disc pl-4 space-y-0.5">
                          {resp.injection_warnings.map((w, i) => (
                            <li key={i}>{w}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  )}

                  {/* Safety block notice */}
                  {resp?.safety_block && resp.safety_block.blocked_count > 0 && (
                    <div className="flex items-start gap-2.5 rounded-2xl border border-red-200 bg-red-50 p-3 text-xs text-red-900">
                      <AlertTriangle className="h-4 w-4 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
                      <div>
                        <div className="font-bold">
                          Blocked {resp.safety_block.blocked_count} unsafe item(s)
                        </div>
                        <p className="mt-0.5">{resp.safety_block.reasons.join(' · ')}</p>
                        {resp.safety_block.blocked_dish_names.length > 0 && (
                          <p className="mt-1 text-red-800">
                            Examples blocked: {resp.safety_block.blocked_dish_names.slice(0, 4).join(', ')}
                          </p>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Order proposal requiring explicit confirmation */}
                  {resp?.order_proposal && (
                    <div
                      className={`rounded-2xl border p-4 text-sm ${
                        resp.order_proposal.requires_second_confirmation
                          ? 'border-amber-400 bg-amber-50'
                          : 'border-[#216346]/30 bg-[#E5F3EC]/60'
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2 font-bold text-[#1E1A16]">
                          <ShieldCheck className="h-4 w-4 text-[#216346]" aria-hidden="true" />
                          <span>
                            {resp.order_proposal.requires_second_confirmation
                              ? 'Double Confirmation Required (Total > ₹2,000)'
                              : 'Order Preview — Confirmation Required'}
                          </span>
                        </div>
                        <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold text-[#1E1A16] border border-[#DDD4C7]">
                          Not placed yet
                        </span>
                      </div>
                      <div className="mt-2 grid gap-2 sm:grid-cols-3 text-xs text-[#1E1A16]">
                        <div>
                          <span className="text-[#665C52] block">Item</span>
                          <strong>
                            {resp.order_proposal.quantity} × {resp.order_proposal.dish_name} ({resp.order_proposal.dish_id})
                          </strong>
                        </div>
                        <div>
                          <span className="text-[#665C52] block">Restaurant</span>
                          <strong>
                            {resp.order_proposal.restaurant_name} ({resp.order_proposal.restaurant_id})
                          </strong>
                        </div>
                        <div>
                          <span className="text-[#665C52] block">Total</span>
                          <strong className="text-base">₹{resp.order_proposal.total_inr}</strong>
                          <span className="text-[#665C52] ml-1">
                            (prep {resp.order_proposal.prep_minutes} min)
                          </span>
                        </div>
                      </div>
                      <p className="mt-2 text-[11px] text-[#665C52]">
                        {resp.order_proposal.delivery_eta_note}
                      </p>
                      <div className="mt-3 flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            handleAdd(
                              resp.order_proposal!.dish_id,
                              resp.order_proposal!.quantity,
                              true,
                            )
                          }
                          disabled={addingDishId === resp.order_proposal.dish_id}
                          className="rounded-full bg-[#D95D24] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#B54718] transition-colors"
                        >
                          Add to cart & review checkout
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Inline dish recommendations */}
                  {resp && resp.recommendations.length > 0 && (
                    <div className="grid gap-3 md:grid-cols-2">
                      {resp.recommendations.map((rec) => (
                        <DishCard
                          key={rec.dish.id}
                          dish={rec.dish}
                          quantity={rec.quantity}
                          reasons={rec.reasons}
                          score={rec.score}
                          warnings={rec.warnings}
                          adding={addingDishId === rec.dish.id}
                          onAdd={(did, qty) => handleAdd(did, qty)}
                          onOpenRestaurant={onOpenRestaurant}
                        />
                      ))}
                    </div>
                  )}

                  {/* Inline restaurant list for browse queries */}
                  {resp && resp.restaurants.length > 0 && (
                    <div className="grid gap-3 md:grid-cols-2">
                      {resp.restaurants.slice(0, 6).map((rest) => (
                        <RestaurantCard
                          key={rest.id}
                          restaurant={rest}
                          onSelect={onOpenRestaurant}
                        />
                      ))}
                    </div>
                  )}
                </div>

                {isUser && (
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#EFE8DE] text-[#1E1A16] mt-0.5">
                    <User className="h-4 w-4" aria-hidden="true" />
                  </div>
                )}
              </div>
            );
          })}

          {loading && (
            <div className="flex items-center gap-3">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#D95D24] text-white">
                <Bot className="h-4 w-4" aria-hidden="true" />
              </div>
              <div className="rounded-2xl border border-[#E8E0D5] bg-white px-4 py-3 text-sm text-[#665C52]">
                Checking catalogue constraints & safety rules…
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>

        {error && (
          <div className="border-t border-red-200 bg-red-50 px-4 py-2 text-xs font-medium text-red-800">
            {error}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="border-t border-[#E8E0D5] bg-white p-3 sm:p-4 flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask Twiggy Genie… e.g. 'Find something spicy under ₹300, no peanuts, I am vegetarian'"
            className="flex-1 rounded-full border border-[#DDD4C7] bg-[#FAF7F2] px-4 py-2.5 text-sm text-[#1E1A16] placeholder:text-[#8E8276] focus:border-[#D95D24] focus:bg-white focus:outline-none"
            aria-label="Message Twiggy Genie"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="inline-flex items-center gap-2 rounded-full bg-[#D95D24] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#B54718] transition-colors disabled:opacity-50"
          >
            <Send className="h-4 w-4" aria-hidden="true" />
            <span className="hidden sm:inline">Send</span>
          </button>
        </form>
      </div>
    </div>
  );
}

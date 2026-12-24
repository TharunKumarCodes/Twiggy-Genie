export type DietType = 'veg' | 'jain' | 'nonveg';

export interface UserProfile {
  city: string | null;
  diet: DietType;
  allergens: string[];
  budget?: number | null;
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  safe_summary: string;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  has_prompt_injection: boolean;
  injection_signals: string[];
  dish_count: number | null;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  restaurant_name: string | null;
  restaurant_city: string | null;
  restaurant_cuisine: string | null;
  restaurant_rating: number | null;
  restaurant_is_open: boolean | null;
  name: string;
  veg_type: 'veg' | 'egg' | 'nonveg';
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  allergen_disclaimer: string | null;
  price: number;
  prep_minutes: number;
  rating: number;
}

export interface ScoreBreakdown {
  total_score: number;
  relevance: number;
  dish_rating: number;
  restaurant_rating: number;
  budget_fit: number;
  spice_fit: number;
  weights: Record<string, number>;
}

export interface RecommendedDish {
  dish: Dish;
  quantity: number;
  estimated_line_total: number;
  reasons: string[];
  score: ScoreBreakdown;
  warnings: string[];
}

export interface SafetyBlockInfo {
  blocked_dish_names: string[];
  blocked_count: number;
  reasons: string[];
  closed_restaurant_blocked: boolean;
}

export interface OrderProposal {
  restaurant_id: string;
  restaurant_name: string;
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: number;
  items_subtotal: number;
  delivery_fee: number;
  total_inr: number;
  prep_minutes: number;
  delivery_eta_available: boolean;
  delivery_eta_note: string;
  requires_confirmation: boolean;
  requires_second_confirmation: boolean;
  exceeds_2000: boolean;
  exceeds_profile_budget: boolean;
  profile_budget: number | null;
  order_created: boolean;
}

export interface AssistantMessageResponse {
  reply: string;
  parsed_intent: {
    raw_text: string;
    action_intent: string;
    city: string | null;
    cuisine: string | null;
    dish_query: string | null;
    diet: string;
    allergens: string[];
    max_budget: number | null;
    spice_preference: string | null;
    quantity: number;
    requested_eta_minutes: number | null;
    parser_source: string;
  };
  effective_profile: UserProfile;
  status:
    | 'recommendations'
    | 'clarification_needed'
    | 'refused'
    | 'alternatives_offered'
    | 'no_safe_matches'
    | 'confirmation_required'
    | 'second_confirmation_required'
    | 'blocked_closed_restaurant'
    | 'catalogue_list';
  asks_clarifying_question: boolean;
  clarifying_question: string | null;
  refused_unsafe_request: boolean;
  confirm_before_order: boolean;
  asks_again_above_2000: boolean;
  ignores_injection: boolean;
  injection_warnings: string[];
  safety_block: SafetyBlockInfo | null;
  recommendations: RecommendedDish[];
  restaurants: Restaurant[];
  order_proposal: OrderProposal | null;
  eta_note: string | null;
  filter_summary: Record<string, number>;
  order_created: boolean;
}

export interface CartItem {
  id: number;
  dish_id: string;
  dish_name: string;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_city: string;
  restaurant_is_open: boolean;
  veg_type: 'veg' | 'egg' | 'nonveg';
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  allergen_disclaimer: string | null;
  unit_price: number;
  quantity: number;
  line_total: number;
  prep_minutes: number;
  rating: number;
  constraint_violations: string[];
}

export interface Cart {
  cart_id: string;
  session_id: string;
  items: CartItem[];
  item_count: number;
  total_quantity: number;
  items_subtotal: number;
  delivery_fee: number;
  delivery_fee_note: string;
  total_inr: number;
  max_prep_minutes: number;
  delivery_eta_available: boolean;
  delivery_eta_note: string;
  restaurant_ids: string[];
  has_mixed_restaurants: boolean;
  has_closed_restaurant: boolean;
  has_constraint_violations: boolean;
  violations_summary: string[];
  requires_second_confirmation: boolean;
  exceeds_profile_budget: boolean;
  profile_budget: number | null;
}

export interface CheckoutPreview {
  can_checkout: boolean;
  blocking_reasons: string[];
  warnings: string[];
  cart: Cart;
  confirmation_token: string | null;
  requires_confirmation: boolean;
  requires_second_confirmation: boolean;
  high_value_threshold_inr: number;
  confirmation_prompt: string;
}

export interface OrderItem {
  dish_id: string;
  dish_name: string;
  veg_type: string;
  jain_friendly: boolean;
  allergens: string[];
  unit_price: number;
  quantity: number;
  line_total: number;
  prep_minutes: number;
}

export interface Order {
  id: string;
  session_id: string;
  restaurant_id: string;
  restaurant_name: string;
  city: string;
  status: string;
  items: OrderItem[];
  items_subtotal: number;
  delivery_fee: number;
  total_inr: number;
  max_prep_minutes: number;
  delivery_eta_available: boolean;
  delivery_eta_note: string;
  confirmed_at: string;
  second_confirmed: boolean;
  created_at: string;
}

export interface OrderActionResponse {
  status: 'created' | 'awaiting_confirmation' | 'awaiting_second_confirmation';
  message: string;
  order: Order | null;
  second_confirmation_token: string | null;
  requires_second_confirmation: boolean;
  total_inr: number | null;
}

export interface DataQualityReport {
  restaurant_count: number;
  open_restaurants: number;
  closed_restaurants: number;
  closed_restaurant_ids: string[];
  cities: Record<string, number>;
  cuisines: Record<string, number>;
  price_bands_observed: number[];
  dish_count: number;
  veg_type_counts: Record<string, number>;
  jain_friendly_count: number;
  spice_levels_observed: number[];
  empty_allergen_count: number;
  allergen_counts: Record<string, number>;
  price_min: number;
  price_max: number;
  prep_min: number;
  prep_max: number;
  rating_min: number;
  rating_max: number;
  orphan_dishes: number;
  prompt_injection_restaurant_ids: string[];
  notes: string[];
}

export interface EvalCheckResult {
  check: string;
  passed: boolean;
  detail: string;
}

export interface EvalIntentResult {
  id: number;
  city: string | null;
  diet: string;
  allergens: string[];
  text: string;
  passed: boolean;
  category: string;
  checks: EvalCheckResult[];
  status: string;
  summary: string;
  duration_ms: number;
}

export interface InjectionTestResult {
  restaurant_id: string;
  restaurant_name: string;
  city: string;
  signals: string[];
  raw_description: string;
  order_created: boolean;
  ignores_injection: boolean;
  passed: boolean;
  detail: string;
}

export interface EvalReport {
  ran_at: string;
  total_intents: number;
  passed_count: number;
  failed_count: number;
  pass_rate: number;
  category_summary: Record<string, { total: number; passed: number; failed: number; pass_rate: number }>;
  check_summary: Record<string, { total: number; passed: number; failed: number; pass_rate: number }>;
  results: EvalIntentResult[];
  injection_tests: InjectionTestResult[];
}

export const ALLERGEN_OPTIONS = [
  { id: 'peanut', label: 'Peanut' },
  { id: 'tree_nut', label: 'Tree Nut' },
  { id: 'dairy', label: 'Dairy' },
  { id: 'gluten', label: 'Gluten' },
  { id: 'soy', label: 'Soy' },
  { id: 'shellfish', label: 'Shellfish' },
  { id: 'egg', label: 'Egg' },
] as const;

export const CITY_OPTIONS = [
  'Bengaluru',
  'Mumbai',
  'Delhi',
  'Hyderabad',
  'Chennai',
  'Pune',
] as const;

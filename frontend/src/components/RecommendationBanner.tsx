import type { Plan } from "../api/types";

interface Props {
  plan: Plan;
}

const WARNING_TEXT: Record<string, string> = {
  fewer_routes_available: "Fewer than 3 distinct truck routes were found for this trip.",
};

export function RecommendationBanner({ plan }: Props) {
  const best = plan.routes.find((r) => r.id === plan.recommendedRouteId);
  const safe = plan.status === "recommended";
  return (
    <section className={`banner ${safe ? "ok" : "danger"}`} aria-live="polite">
      <h2>{safe ? `Take ${best?.label ?? "the recommended route"}` : "No safe route at this departure time."}</h2>
      <p>{plan.reason}</p>
      {!safe && best && <p className="muted">Least risky option highlighted: {best.label}.</p>}
      {plan.warnings.map((w) => (
        <p key={w} className="banner-warning">
          {WARNING_TEXT[w] ?? w}
        </p>
      ))}
    </section>
  );
}

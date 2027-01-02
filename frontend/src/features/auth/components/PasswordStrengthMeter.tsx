import { calculatePasswordStrength } from "../utils/password-strength";

interface PasswordStrengthMeterProps {
  password?: string;
  className?: string;
}

export function PasswordStrengthMeter({
  password = "",
  className = "",
}: PasswordStrengthMeterProps) {
  if (!password) {
    return null;
  }

  const { score, label, colorClass, feedback } =
    calculatePasswordStrength(password);

  return (
    <div className={`space-y-1.5 pt-1 ${className}`} aria-live="polite">
      <div className="flex items-center justify-between text-xs">
        <span className="text-muted-foreground font-medium">
          Força da senha:
        </span>
        <span
          className={`font-semibold ${
            score === 0
              ? "text-destructive"
              : score === 1 || score === 2
                ? "text-warning-subtle-foreground"
                : "text-success-subtle-foreground"
          }`}
        >
          {label}
        </span>
      </div>

      <div className="grid grid-cols-4 gap-1 h-1.5 w-full bg-muted rounded-full overflow-hidden p-0.5">
        {[1, 2, 3, 4].map((step) => {
          const isActive = score >= step;
          return (
            <div
              key={step}
              className={`h-full rounded-full transition-colors ${
                isActive ? colorClass : "bg-transparent"
              }`}
            />
          );
        })}
      </div>

      {feedback && score < 3 ? (
        <p className="text-xs text-muted-foreground leading-tight">
          {feedback}
        </p>
      ) : null}
    </div>
  );
}

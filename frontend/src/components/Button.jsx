import { cn } from "../lib/cn.js";

const VARIANTS = {
  primary: "btn-primary",
  secondary: "btn-secondary",
  ghost: "btn-ghost",
};

const SIZES = {
  sm: "px-2.5 py-1.5 text-xs",
  md: "",
  lg: "px-5 py-3 text-sm",
};

export default function Button({
  children,
  variant = "primary",
  size = "md",
  icon: Icon,
  className,
  type = "button",
  ...props
}) {
  return (
    <button type={type} className={cn(VARIANTS[variant] ?? VARIANTS.primary, SIZES[size], className)} {...props}>
      {Icon && <Icon size={size === "sm" ? 14 : 16} />}
      {children}
    </button>
  );
}

import type { ComponentProps } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const styles = cva("button", { variants: { variant: {
  default: "button-primary", outline: "button-outline", ghost: "button-ghost", danger: "button-danger",
} }, defaultVariants: { variant: "default" } });

export function Button({ className, variant, type = "button", ...props }: ComponentProps<"button"> & VariantProps<typeof styles>) {
  return <button className={cn(styles({ variant }), className)} type={type} {...props} />;
}

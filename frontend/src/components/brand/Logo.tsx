import { useState } from "react";
import { BookOpenText } from "lucide-react";
import { cn } from "../../lib/utils";
import { brand } from "./brand.config";

type LogoProps = {
  variant?: "full" | "mark";
  size?: number;
  showWordmark?: boolean;
  className?: string;
};

// Shared university seal for the sidebar, mobile header, and sign-in page.
export function Logo({
  variant = "mark",
  size = variant === "full" ? 400 : 36,
  showWordmark = true,
  className,
}: LogoProps) {
  const [failed, setFailed] = useState(false);
  return (
    <span className={cn("brand-logo", `brand-logo-${variant}`, className)}>
      {failed ? (
        <span className="brand-fallback">
          <BookOpenText aria-hidden="true" />
          <span role="status">University logo unavailable</span>
        </span>
      ) : (
        <img
          className="brand-mascot"
          src="/brand/slsu-512.png"
          alt={brand.logoAlt}
          style={{ height: size, width: size }}
          onError={() => setFailed(true)}
          decoding="async"
        />
      )}
      {showWordmark && (
        <span className="brand-wordmark">
          {brand.productName.slice(0, -brand.highlightedWord.length)}
          <span>{brand.highlightedWord}</span>
        </span>
      )}
    </span>
  );
}

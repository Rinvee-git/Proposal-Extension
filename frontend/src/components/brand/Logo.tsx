import { useState } from "react";
import { BookOpenText } from "lucide-react";
import { cn } from "../../lib/utils";
import { brand } from "./brand.config";

type LogoProps = {
  variant?: "full" | "mark";
  artwork?: "seal" | "mascot";
  size?: number;
  showWordmark?: boolean;
  className?: string;
};

// Use the university seal in app navigation and Mighty Kingfisher on sign-in.
export function Logo({
  variant = "mark",
  artwork = variant === "full" ? "mascot" : "seal",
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
          <span role="status">Brand artwork unavailable</span>
        </span>
      ) : (
        <img
          className="brand-mascot"
          src={
            artwork === "mascot"
              ? variant === "full"
                ? "/brand/mascot.png"
                : "/brand/mascot-mark-transparent.png"
              : "/brand/slsu-512.png"
          }
          alt={artwork === "mascot" ? brand.mascotAlt : brand.logoAlt}
          style={{
            height: size,
            width: variant === "full" && artwork === "mascot" ? "auto" : size,
          }}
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

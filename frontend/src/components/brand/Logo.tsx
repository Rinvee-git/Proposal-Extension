import { BookOpenText } from "lucide-react";
import { cn } from "../../lib/utils";

// The single replacement point for a future owner-supplied logo.
export function Logo({ large = false }: { large?: boolean }) {
  return (
    <span className={cn("brand-logo", large && "brand-logo-large")}>
      <span className="brand-symbol" aria-hidden="true">
        <BookOpenText />
      </span>
      <span className="brand-wordmark">
        Proposal <span>Converter</span>
      </span>
    </span>
  );
}

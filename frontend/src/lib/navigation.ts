import { createContext } from "react";
export const SaveBeforeNavigation = createContext<
  ((save: () => Promise<void>) => () => void) | null
>(null);

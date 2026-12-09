import { useEffect, type RefObject } from "react";

// Decoration only: no React render or layout read for each pointer event.
export function useLoginParallax(
  ref: RefObject<HTMLDivElement>,
  active: boolean,
) {
  useEffect(() => {
    const node = ref.current;
    const media = matchMedia(
      "(hover: hover) and (pointer: fine) and (min-width: 900px)",
    );
    if (!node || !active) return;
    let frame = 0;
    let x = 0,
      y = 0,
      targetX = 0,
      targetY = 0,
      velocityX = 0,
      velocityY = 0,
      lastTime = 0;
    const draw = (time: number) => {
      // Analytic critically damped spring: consistent at different refresh rates.
      const dt = Math.min((time - lastTime) / 1000, 0.05);
      lastTime = time;
      const speed = node.hasAttribute("data-cursor-active") ? 14 : 10;
      const decay = Math.exp(-speed * dt);
      const offsetX = x - targetX,
        offsetY = y - targetY;
      const momentumX = velocityX + speed * offsetX;
      const momentumY = velocityY + speed * offsetY;
      x = targetX + (offsetX + momentumX * dt) * decay;
      y = targetY + (offsetY + momentumY * dt) * decay;
      velocityX = (velocityX - speed * momentumX * dt) * decay;
      velocityY = (velocityY - speed * momentumY * dt) * decay;
      const settled =
        Math.abs(targetX - x) + Math.abs(targetY - y) < 0.001 &&
        Math.abs(velocityX) + Math.abs(velocityY) < 0.003;
      if (settled) {
        x = targetX;
        y = targetY;
        velocityX = velocityY = 0;
      }
      node.style.setProperty("--scene-x", x.toFixed(4));
      node.style.setProperty("--scene-y", y.toFixed(4));
      frame = settled ? 0 : requestAnimationFrame(draw);
    };
    const schedule = () => {
      if (!frame) {
        lastTime = performance.now();
        frame = requestAnimationFrame(draw);
      }
    };
    const reset = () => {
      targetX = targetY = 0;
      node.removeAttribute("data-cursor-active");
      schedule();
    };
    const move = (event: PointerEvent) => {
      if (!media.matches || event.pointerType !== "mouse") return;
      targetX = Math.max(-1, Math.min(1, (event.clientX / innerWidth) * 2 - 1));
      targetY = Math.max(
        -1,
        Math.min(1, (event.clientY / innerHeight) * 2 - 1),
      );
      node.dataset.cursorActive = "true";
      schedule();
    };
    const leave = (event: PointerEvent) => {
      if (!event.relatedTarget) reset();
    };
    window.addEventListener("pointermove", move, { passive: true });
    window.addEventListener("pointerout", leave);
    window.addEventListener("blur", reset);
    media.addEventListener("change", reset);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerout", leave);
      window.removeEventListener("blur", reset);
      media.removeEventListener("change", reset);
      node.removeAttribute("data-cursor-active");
      node.style.removeProperty("--scene-x");
      node.style.removeProperty("--scene-y");
    };
  }, [ref, active]);
}

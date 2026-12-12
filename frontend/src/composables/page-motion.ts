// Page fade between routes, driven by timers instead of Vue's CSS transition detection.
// Vue starts and ends a CSS transition on animation frames, which browsers pause in tabs that
// are hidden or not painted. A route change there (say, from a notification) left every old
// page stacked on screen. Timers keep running (throttled at worst), so a page always leaves.
// The classes are the same ones base.css styles, so the look is unchanged.
type Done = () => void;

const LEAVE_MS = 120;
const ENTER_MS = 320;
const ENTER = ["page-enter-from", "page-enter-active"];
const LEAVE = ["page-leave-active", "page-leave-to"];
const timers = new WeakMap<Element, number>();

function finish(el: Element, classes: string[], done: Done, ms: number) {
  window.clearTimeout(timers.get(el));
  timers.set(el, window.setTimeout(() => { el.classList.remove(...classes); timers.delete(el); done(); }, ms));
}

function cancel(el: Element, classes: string[]) {
  window.clearTimeout(timers.get(el));
  timers.delete(el);
  el.classList.remove(...classes);
}

export const pageFade = {
  css: false,
  onBeforeEnter: (el: Element) => el.classList.add(...ENTER),
  onEnter(el: Element, done: Done) {
    void (el as HTMLElement).offsetWidth; // start from the "from" state before it is removed
    el.classList.remove("page-enter-from");
    finish(el, ENTER, done, ENTER_MS);
  },
  onEnterCancelled: (el: Element) => cancel(el, ENTER),
  onLeave(el: Element, done: Done) {
    el.classList.add("page-leave-active");
    void (el as HTMLElement).offsetWidth;
    el.classList.add("page-leave-to");
    finish(el, LEAVE, done, LEAVE_MS);
  },
  onLeaveCancelled: (el: Element) => cancel(el, LEAVE),
};

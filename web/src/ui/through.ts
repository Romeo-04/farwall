/**
 * While a page changes from one state to the next, the browser shows pictures of it, and a click on a
 * picture reaches nothing. So the click ends the move and goes on to what lies at that place.
 */
export function passClicksOn() {
  addEventListener('click', (event) => {
    const move = document.activeViewTransition;
    if (!move || event.target !== document.documentElement || event.detail > 1) return; // The second half of a double click was meant for what is gone.
    move.skipTransition();
    const under = document.elementFromPoint(event.clientX, event.clientY);
    if (under instanceof HTMLElement) under.click();
  });
}

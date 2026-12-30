{
  const required = (parent, selector) => {
    const element = parent.querySelector(selector);
    if (!element) throw new Error(`The band page is missing ${selector}.`);
    return element;
  };

  const bindSize = (controls, frame) => {
    const range = required(controls, "[data-size-range]");
    const pixels = required(controls, "[data-size-px]");
    const columns = required(controls, "[data-size-columns]");
    const presets = [...controls.querySelectorAll("[data-size-preset]")];
    const setWidth = (width) => {
      frame.style.inlineSize = `${width}px`;
    };
    const showWidth = () => {
      const width = Math.round(frame.getBoundingClientRect().width);
      pixels.textContent = String(width);
      range.value = String(width);
      for (const preset of presets) preset.setAttribute("aria-pressed", String(Number(preset.dataset.sizePreset) === width));
    };
    range.addEventListener("input", () => setWidth(range.valueAsNumber));
    for (const preset of presets) preset.addEventListener("click", () => setWidth(Number(preset.dataset.sizePreset)));
    document.addEventListener("band-columns", (event) => {
      columns.textContent = String(event.detail);
    });
    new ResizeObserver(showWidth).observe(frame);
    showWidth();
  };

  bindSize(required(document, "[data-size]"), required(document, "[data-frame]"));
}

{
  const bindTabs = (root) => {
    const buttons = [...root.querySelectorAll("[data-tab]")];
    const panels = [...root.querySelectorAll("[data-tab-panel]")];
    const show = (name) => {
      for (const button of buttons) button.setAttribute("aria-pressed", String(button.dataset.tab === name));
      for (const panel of panels) panel.hidden = panel.dataset.tabPanel !== name;
    };
    for (const button of buttons) button.addEventListener("click", () => show(button.dataset.tab));
    show(buttons[0].dataset.tab);
  };

  const bindDrawer = (drawer) => {
    const title = drawer.querySelector("[data-drawer-title]");
    const body = drawer.querySelector("[data-drawer-body]");
    const texts = new Map([...document.querySelectorAll("template[data-text]")].map((text) => [text.dataset.text, text]));
    document.addEventListener("click", (event) => {
      const button = event.target.closest("[data-part]");
      const text = button && texts.get(button.dataset.part);
      if (!text) return;
      title.textContent = text.dataset.title;
      body.replaceChildren(text.content.cloneNode(true));
      drawer.showModal();
      body.scrollTop = 0;
    });
    drawer.addEventListener("click", (event) => {
      if (event.target === drawer || event.target.closest("[data-drawer-close]")) drawer.close();
    });
  };

  bindTabs(document.querySelector("[data-setup]"));
  bindDrawer(document.querySelector("[data-drawer]"));
}

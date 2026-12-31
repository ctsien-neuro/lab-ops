// dsh-lab-ops browser adapter for DeepSeek Harness Web UI.
// Registers a sidebar entry and renders the shared offline dashboard.html via
// same-origin HTTP route (/api/lab-ops/dashboard.html?transport=http).

(function registerLabOpsClient() {
  const NS = "lab-ops";
  const PANEL_ID = "lab-ops";
  const inject = ["slots", "locale"];

  const zh = {
    navTitle: "Lab Ops",
    pageTitle: "Lab Ops · 实验室只读看板",
  };
  const en = {
    navTitle: "Lab Ops",
    pageTitle: "Lab Ops · Read-Only Dashboard",
  };

  function factory(require) {
    const bundleModule = { exports: {} };
    Object.defineProperty(bundleModule.exports, Symbol.toStringTag, { value: "Module" });
    const react = require("react");

    function PanelIcon(props) {
      const size = (props && props.size) ? props.size : 16;
      return react.createElement(
        "svg",
        {
          width: size,
          height: size,
          viewBox: "0 0 24 24",
          fill: "none",
          stroke: "currentColor",
          strokeWidth: 1.8,
          strokeLinecap: "round",
          strokeLinejoin: "round",
          "aria-hidden": true,
        },
        react.createElement("rect", { x: 3, y: 7, width: 3, height: 13, rx: 1 }),
        react.createElement("rect", { x: 7.5, y: 5, width: 3, height: 15, rx: 1 }),
        react.createElement("rect", { x: 12, y: 3, width: 3, height: 17, rx: 1 }),
        react.createElement("rect", { x: 16.5, y: 6, width: 3, height: 14, rx: 1 }),
        react.createElement("line", { x1: 2, y1: 21, x2: 22, y2: 21 }),
      );
    }

    function LabOpsPage(props) {
      const t = props && typeof props.t === "function" ? props.t : (k) => en[k] || k;
      react.useEffect(() => {
        if (typeof window === "undefined") return undefined;
        const onMessage = (event) => {
          if (event.origin !== window.location.origin) return;
          const data = event.data;
          if (!data || data.type !== "lab-ops:prompt" || typeof data.text !== "string") return;
          if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
            navigator.clipboard.writeText(data.text).catch(() => undefined);
          }
        };
        window.addEventListener("message", onMessage);
        return () => window.removeEventListener("message", onMessage);
      }, []);

      return react.createElement(
        "div",
        {
          style: {
            width: "100%",
            height: "100%",
            display: "flex",
            flexDirection: "column",
            minHeight: 0,
            overflow: "hidden",
          },
        },
        react.createElement("iframe", {
          src: "/api/lab-ops/dashboard.html?transport=http",
          title: t("pageTitle"),
          sandbox: "allow-scripts allow-same-origin allow-forms",
          style: {
            width: "100%",
            height: "100%",
            flex: 1,
            border: 0,
            display: "block",
          },
        }),
      );
    }

    function apply(ctx) {
      if (ctx.effect && ctx.locale && typeof ctx.locale.register === "function") {
        ctx.effect(() => ctx.locale.register(NS, { zh, en }), "dsh-lab-ops: locale");
      }
      const t = ctx.locale && typeof ctx.locale.bind === "function" ? ctx.locale.bind(NS) : (k) => zh[k] || k;

      ctx.slots.inject("sidebar.panellist", () =>
        ctx.slots.register(
          {
            name: "sidebar.panellist",
            id: PANEL_ID,
            order: 2,
            label: () => t("navTitle"),
            locale: NS,
          },
          PanelIcon,
        ),
      );
      ctx.slots.inject("main", () =>
        ctx.slots.register(
          {
            name: "main",
            key: PANEL_ID,
            locale: NS,
            inject: () => ({ t }),
          },
          LabOpsPage,
        ),
      );
    }

    bundleModule.exports.NS = NS;
    bundleModule.exports.inject = inject;
    bundleModule.exports.apply = apply;
    return bundleModule.exports;
  }

  if (typeof window !== "undefined" && window.__ModuleLoader__ && typeof window.__ModuleLoader__.load === "function") {
    window.__ModuleLoader__.load({
      id: "dsh-lab-ops",
      factory,
    });
  }
})();

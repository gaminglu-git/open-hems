class OpenHemsPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._rendered = false;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._rendered) {
      this._renderShell();
      this._rendered = true;
    }
    this._updateValues();
  }

  _findEntity(domain, suffix) {
    if (!this._hass || !this._hass.states) return null;
    const prefix = `${domain}.open_hems_`;
    for (const [id, stateObj] of Object.entries(this._hass.states)) {
      if (id.startsWith(prefix) && id.endsWith(suffix)) {
        return stateObj;
      }
    }
    // Fallback: Suche nach beliebiger Entity mit passendem Suffix aus unserer Integration
    for (const [id, stateObj] of Object.entries(this._hass.states)) {
      if (id.startsWith(`${domain}.`) && id.includes("open_hems") && id.endsWith(suffix)) {
        return stateObj;
      }
    }
    return null;
  }

  _renderShell() {
    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          min-height: 100vh;
          background: var(--primary-background-color, #111);
          color: var(--primary-text-color, #fff);
          font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
          padding: 16px;
          box-sizing: border-box;
        }
        .container {
          max-width: 960px;
          margin: 0 auto;
        }
        .header {
          display: flex;
          align-items: center;
          justify-content: space-between;
          margin-bottom: 20px;
          flex-wrap: wrap;
          gap: 12px;
        }
        .title {
          font-size: 24px;
          font-weight: 600;
          margin: 0;
        }
        .subtitle {
          font-size: 13px;
          color: var(--secondary-text-color, #aaa);
          margin-top: 4px;
        }
        .grid {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
          gap: 16px;
        }
        .card {
          background: var(--card-background-color, #1c1c1c);
          border-radius: 12px;
          padding: 18px;
          box-shadow: var(--ha-card-box-shadow, 0 2px 6px rgba(0,0,0,0.2));
          border: 1px solid var(--divider-color, rgba(255,255,255,0.08));
        }
        .card-label {
          font-size: 13px;
          color: var(--secondary-text-color, #aaa);
          margin-bottom: 8px;
        }
        .card-value {
          font-size: 22px;
          font-weight: 600;
        }
        .badge {
          display: inline-block;
          padding: 4px 10px;
          border-radius: 999px;
          font-size: 12px;
          font-weight: 600;
        }
        .badge-ok {
          background: rgba(76, 175, 80, 0.2);
          color: #4caf50;
        }
        .badge-warn {
          background: rgba(244, 67, 54, 0.2);
          color: #f44336;
        }
        .btn {
          margin-top: 10px;
          padding: 8px 14px;
          border: none;
          border-radius: 8px;
          cursor: pointer;
          font-size: 14px;
          font-weight: 500;
          background: var(--primary-color, #03a9f4);
          color: #fff;
        }
        .btn-secondary {
          background: var(--secondary-background-color, #333);
          color: var(--primary-text-color, #fff);
        }
      </style>
      <div class="container">
        <div class="header">
          <div>
            <h1 class="title">Open-HEMS Übersicht</h1>
            <div class="subtitle">Lokale § 14a-, PV-Überschuss- und Preissteuerung</div>
          </div>
          <span id="p14a-badge" class="badge badge-ok">Normalbetrieb</span>
        </div>

        <div class="grid">
          <div class="card">
            <div class="card-label">Aktive Regelentscheidung</div>
            <div id="status-val" class="card-value">–</div>
          </div>
          <div class="card">
            <div class="card-label">Berechneter Leistungssollwert</div>
            <div id="target-val" class="card-value">– W</div>
          </div>
          <div class="card">
            <div class="card-label">§ 14a-Mindestleistung (P_min,EMS)</div>
            <div id="limit-val" class="card-value">– W</div>
          </div>
          <div class="card">
            <div class="card-label">Manueller Komfort-Override</div>
            <div id="override-val" class="card-value">Aus</div>
            <button id="override-btn" class="btn">Umschalten</button>
          </div>
        </div>
      </div>
    `;

    this.shadowRoot.getElementById("override-btn").addEventListener("click", () => {
      const sw = this._findEntity("switch", "komfort_override") || this._findEntity("switch", "comfort_override");
      if (sw && this._hass) {
        this._hass.callService("switch", "toggle", { entity_id: sw.entity_id });
      }
    });
  }

  _updateValues() {
    if (!this._hass) return;
    const statusEnt =
      this._findEntity("sensor", "regelungsstatus") ||
      this._findEntity("sensor", "status");
    const targetEnt =
      this._findEntity("sensor", "berechneter_leistungssollwert") ||
      this._findEntity("sensor", "target_power");
    const p14aEnt =
      this._findEntity("binary_sensor", "14a_dimmung_aktiv") ||
      this._findEntity("binary_sensor", "p14a_active");
    const overrideEnt =
      this._findEntity("switch", "komfort_override") ||
      this._findEntity("switch", "comfort_override");

    const statusEl = this.shadowRoot.getElementById("status-val");
    const targetEl = this.shadowRoot.getElementById("target-val");
    const limitEl = this.shadowRoot.getElementById("limit-val");
    const badgeEl = this.shadowRoot.getElementById("p14a-badge");
    const overrideEl = this.shadowRoot.getElementById("override-val");

    statusEl.textContent = statusEnt ? statusEnt.state : "Nicht verfügbar";
    targetEl.textContent = targetEnt ? `${targetEnt.state} W` : "– W";

    const limitW = statusEnt?.attributes?.p14a_limit_w ?? p14aEnt?.attributes?.p14a_limit_w;
    limitEl.textContent = limitW !== undefined ? `${limitW} W` : "– W";

    const p14aOn = p14aEnt?.state === "on";
    const failsafe = Boolean(p14aEnt?.attributes?.failsafe_triggered);
    if (p14aOn) {
      badgeEl.textContent = failsafe ? "§ 14a Fail-Safe aktiv" : "§ 14a-Dimmung aktiv";
      badgeEl.className = "badge badge-warn";
    } else {
      badgeEl.textContent = "Normalbetrieb";
      badgeEl.className = "badge badge-ok";
    }

    overrideEl.textContent = overrideEnt?.state === "on" ? "Aktiv" : "Aus";
  }
}

customElements.define("open-hems-panel", OpenHemsPanel);

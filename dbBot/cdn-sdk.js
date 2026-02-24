/**
 * ╔══════════════════════════════════════════════════════════╗
 * ║   Discord CDN — JavaScript SDK                           ║
 * ║   Use this in your HTML/React/Next.js website            ║
 * ╚══════════════════════════════════════════════════════════╝
 *
 * Usage (HTML):
 *   <script src="cdn-sdk.js"></script>
 *   <script>
 *     const cdn = new DiscordCDN("http://localhost:5000");
 *     const file = await cdn.getFile("A1B2C3D4");
 *   </script>
 *
 * Usage (ES Module / React / Next.js):
 *   import DiscordCDN from "./cdn-sdk.js";
 *   const cdn = new DiscordCDN(process.env.NEXT_PUBLIC_CDN_URL);
 */

class DiscordCDN {
  /**
   * @param {string} baseUrl  - Your API server URL (e.g. "http://localhost:5000")
   * @param {string} [apiKey] - API key for write operations (keep secret, server-side only)
   */
  constructor(baseUrl = "http://localhost:5000", apiKey = null) {
    this.baseUrl = baseUrl.replace(/\/$/, "");
    this.apiKey  = apiKey;
  }

  // ── Internal fetch ─────────────────────────────────────────
  async #request(path, options = {}) {
    const headers = { "Content-Type": "application/json", ...options.headers };
    if (this.apiKey) headers["X-API-Key"] = this.apiKey;

    const res = await fetch(`${this.baseUrl}${path}`, { ...options, headers });
    const data = await res.json();

    if (!data.success) throw new Error(data.error || "API Error");
    return data;
  }

  // ══════════════════════════════════════════════════════════
  //  READ METHODS (no API key needed)
  // ══════════════════════════════════════════════════════════

  /**
   * Get a single file by ID
   * @param {string} fileId - e.g. "A1B2C3D4"
   * @returns {Promise<File>}
   */
  async getFile(fileId) {
    const data = await this.#request(`/api/file/${fileId}`);
    return data.file;
  }

  /**
   * Get direct CDN URL for a file
   * @param {string} fileId
   * @returns {Promise<string>} CDN URL
   */
  async getUrl(fileId) {
    const file = await this.getFile(fileId);
    return file.url;
  }

  /**
   * Get proxy URL (served through your API, avoids CORS)
   * @param {string} fileId
   * @returns {string}
   */
  proxyUrl(fileId) {
    return `${this.baseUrl}/api/proxy/${fileId}`;
  }

  /**
   * List files with optional filters
   * @param {Object} opts
   * @param {string}  [opts.category]
   * @param {string}  [opts.type]       - "Image" | "Video" | "Audio" | "Document" | "File"
   * @param {string}  [opts.tag]
   * @param {number}  [opts.limit=50]
   * @param {number}  [opts.offset=0]
   * @param {string}  [opts.sort]       - "newest" | "oldest" | "name"
   * @returns {Promise<{files, total, has_more}>}
   */
  async listFiles(opts = {}) {
    const params = new URLSearchParams();
    if (opts.category) params.set("category", opts.category);
    if (opts.type)     params.set("type",     opts.type);
    if (opts.tag)      params.set("tag",      opts.tag);
    if (opts.limit)    params.set("limit",    opts.limit);
    if (opts.offset)   params.set("offset",   opts.offset);
    if (opts.sort)     params.set("sort",     opts.sort);

    const data = await this.#request(`/api/files?${params}`);
    return { files: data.files, total: data.total, hasMore: data.has_more };
  }

  /**
   * Search files by name, tag, category, or description
   * @param {string} query
   * @param {number} [limit=20]
   * @returns {Promise<File[]>}
   */
  async search(query, limit = 20) {
    const data = await this.#request(`/api/search?q=${encodeURIComponent(query)}&limit=${limit}`);
    return data.results;
  }

  /**
   * Get all categories
   * @returns {Promise<Category[]>}
   */
  async getCategories() {
    const data = await this.#request("/api/categories");
    return data.categories;
  }

  /**
   * Get storage statistics
   * @returns {Promise<Stats>}
   */
  async getStats() {
    const data = await this.#request("/api/stats");
    return data.stats;
  }

  /**
   * Check if the API server is online
   * @returns {Promise<boolean>}
   */
  async isOnline() {
    try {
      await this.#request("/health");
      return true;
    } catch {
      return false;
    }
  }

  // ══════════════════════════════════════════════════════════
  //  WRITE METHODS (API key required)
  // ══════════════════════════════════════════════════════════

  /**
   * Register an external URL as a CDN file
   * @param {Object} opts
   * @param {string}   opts.url         - Direct file URL
   * @param {string}   [opts.name]      - Display name
   * @param {string}   [opts.category]
   * @param {string[]} [opts.tags]
   * @param {string}   [opts.description]
   * @returns {Promise<File>}
   */
  async registerUrl(opts) {
    const data = await this.#request("/api/upload-url", {
      method: "POST",
      body:   JSON.stringify(opts)
    });
    return data.file;
  }

  /**
   * Update file metadata
   * @param {string} fileId
   * @param {Object} updates  - { name, category, tags, description }
   * @returns {Promise<File>}
   */
  async updateFile(fileId, updates) {
    const data = await this.#request(`/api/file/${fileId}`, {
      method: "PATCH",
      body:   JSON.stringify(updates)
    });
    return data.file;
  }

  /**
   * Delete a file from the database
   * @param {string} fileId
   * @returns {Promise<{message: string}>}
   */
  async deleteFile(fileId) {
    return this.#request(`/api/file/${fileId}`, { method: "DELETE" });
  }

  // ══════════════════════════════════════════════════════════
  //  UI HELPERS
  // ══════════════════════════════════════════════════════════

  /**
   * Inject an image into an <img> element using a file ID
   * @param {string} fileId
   * @param {string|HTMLElement} target - CSS selector or element
   * @param {boolean} [useProxy=false]  - Use proxy URL instead of direct CDN
   */
  async injectImage(fileId, target, useProxy = false) {
    const el = typeof target === "string" ? document.querySelector(target) : target;
    if (!el) throw new Error(`Target element not found: ${target}`);
    if (useProxy) {
      el.src = this.proxyUrl(fileId);
    } else {
      const file = await this.getFile(fileId);
      el.src = file.url;
      el.alt = file.name;
    }
  }

  /**
   * Render a file gallery into a container element
   * @param {string|HTMLElement} container
   * @param {Object} [opts] - Same as listFiles() options
   */
  async renderGallery(container, opts = {}) {
    const el = typeof container === "string" ? document.querySelector(container) : container;
    if (!el) throw new Error(`Container not found: ${container}`);

    const { files } = await this.listFiles({ type: "Image", ...opts });

    el.innerHTML = files.map(file => `
      <div class="cdn-item" data-id="${file.id}">
        <img src="${file.url}" alt="${file.name}" loading="lazy" />
        <div class="cdn-info">
          <span class="cdn-name">${file.name}</span>
          <span class="cdn-size">${file.size_human}</span>
          ${file.category ? `<span class="cdn-cat">${file.category}</span>` : ""}
        </div>
      </div>
    `).join("");
  }
}

// ── Export ────────────────────────────────────────────────────
if (typeof module !== "undefined") module.exports = DiscordCDN;  // Node.js
if (typeof window  !== "undefined") window.DiscordCDN = DiscordCDN; // Browser

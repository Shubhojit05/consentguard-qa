document.addEventListener('DOMContentLoaded', () => {
    const startBtn = document.getElementById('start-scan-btn');
    const urlInput = document.getElementById('url');
    const regionSelect = document.getElementById('region');
    const actionSelect = document.getElementById('action');
    const resultsArea = document.getElementById('results-area');
    const loader = document.getElementById('loader');
    const resultContent = document.getElementById('result-content');
    const errorMessage = document.getElementById('error-message');

    const onetrustStatus = document.getElementById('onetrust-status');
    const actionTaken = document.getElementById('action-taken');
    const bannerReappeared = document.getElementById('banner-reappeared');
    const cookieList = document.getElementById('cookie-list');
    const secondVisitCookieList = document.getElementById('second-visit-cookie-list');
    const pixelList = document.getElementById('pixel-list');

    // --- Theme Logic ---
    const themeToggle = document.getElementById('theme-toggle');
    const savedTheme = localStorage.getItem('theme') || 'light';

    // Apply initial theme
    if (savedTheme === 'dark') {
        document.documentElement.setAttribute('data-theme', 'dark');
        if (themeToggle) themeToggle.textContent = '☀️';
    }

    if (themeToggle) {
        themeToggle.addEventListener('click', () => {
            const currentTheme = document.documentElement.getAttribute('data-theme');
            const newTheme = currentTheme === 'dark' ? 'light' : 'dark';

            document.documentElement.setAttribute('data-theme', newTheme);
            localStorage.setItem('theme', newTheme);
            themeToggle.textContent = newTheme === 'dark' ? '☀️' : '🌙';
        });
    }

    // Helper for Mode Toggling (QA vs Implementation)
    const modeToggle = document.getElementById('app-mode-toggle');
    const qaContainer = document.getElementById('qa-mode-container');
    const impContainer = document.getElementById('implementation-mode-container');

    if (modeToggle) {
        modeToggle.addEventListener('change', (e) => {
            if (e.target.checked) {
                // Implementation Mode
                qaContainer.classList.add('hidden');
                impContainer.classList.remove('hidden');
            } else {
                // QA Mode (Default)
                qaContainer.classList.remove('hidden');
                impContainer.classList.add('hidden');
            }
        });
    }
    // -------------------

    startBtn.addEventListener('click', async () => {
        const url = urlInput.value;
        const region = regionSelect.value;
        const action = actionSelect.value;

        if (!url) {
            alert("Please enter a valid URL");
            return;
        }

        // UI Reset
        resultsArea.classList.remove('hidden');
        loader.classList.remove('hidden');
        resultContent.classList.add('hidden');
        errorMessage.classList.add('hidden');
        startBtn.disabled = true;

        try {
            const response = await fetch('/scan', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ url, region, action })
            });

            const data = await response.json();

            if (response.ok) {
                // Update UI with results
                onetrustStatus.textContent = data.onetrust_detected ? "Detected" : "Not Found";
                onetrustStatus.style.color = data.onetrust_detected ? "var(--success-color)" : "var(--error-color)";

                // GTM ID
                const gtmId = document.getElementById('gtm-id');
                gtmId.textContent = data.gtm_id || "Not Found";
                gtmId.style.color = data.gtm_id ? "var(--success-color)" : "var(--text-muted)";

                // GA4 ID
                const ga4Id = document.getElementById('ga4-id');
                ga4Id.textContent = data.ga4_id || "Not Found";
                ga4Id.style.color = data.ga4_id ? "var(--success-color)" : "var(--text-muted)";

                // Cookie Compliance
                const cookieCompliance = document.getElementById('compliance-status');
                if (data.cookie_compliance) {
                    cookieCompliance.textContent = data.cookie_compliance.status;
                    cookieCompliance.style.color = data.cookie_compliance.status === "PASS" ? "var(--success-color)" : "var(--error-color)";

                    if (data.cookie_compliance.status === "FAIL") {
                        // Append new cookies details to the cookies list or a specific area
                        cookieCompliance.textContent += " (New cookies found)";
                    }
                } else {
                    cookieCompliance.textContent = "--";
                    cookieCompliance.style.color = "var(--text-muted)";
                }

                actionTaken.textContent = data.action_taken || "None";

                // Second Visit Banner Status
                if (data.second_visit) {
                    bannerReappeared.textContent = data.second_visit.banner_reappeared ? "Yes" : "No";
                    bannerReappeared.style.color = data.second_visit.banner_reappeared ? "var(--error-color)" : "var(--success-color)";
                } else {
                    bannerReappeared.textContent = "--";
                }

                const renderCookies = (cookies, containerId, newCookies = []) => {
                    const container = document.getElementById(containerId);
                    container.innerHTML = '';

                    if (!cookies || cookies.length === 0) {
                        container.innerHTML = '<li class="no-data">No cookies found.</li>';
                        return;
                    }

                    cookies.forEach(cookie => {
                        const item = document.createElement('li');
                        let isNew = newCookies.some(newCookie => newCookie.name === cookie.name && newCookie.domain === cookie.domain);
                        item.className = `cookie-item ${isNew ? 'new-cookie-highlight' : ''}`;

                        item.innerHTML = `
                            <div class="cookie-details-row">
                                <span class="detail-box name-box" title="Name">
                                    <span class="box-label">Name</span>
                                    <span class="box-value">${cookie.name}</span>
                                </span>
                                <span class="detail-box domain-box" title="Domain">
                                    <span class="box-label">Domain</span>
                                    <span class="box-value">${cookie.domain}</span>
                                </span>
                            </div>
                            <div class="cookie-details-row">
                                <span class="detail-box expiry-box" title="Expires">
                                    <span class="box-label">Expires</span>
                                    <span class="box-value">${cookie.expires !== -1 ? new Date(cookie.expires * 1000).toLocaleDateString() : 'Session'}</span>
                                </span>
                                <span class="detail-box path-box" title="Path">
                                    <span class="box-label">Path</span>
                                    <span class="box-value">${cookie.path}</span>
                                </span>
                            </div>
                            ${isNew ? '<div class="new-badge">NEW</div>' : ''}
                        `;
                        container.appendChild(item);
                    });
                };

                // Cookies (1st Visit)
                renderCookies(data.cookies, 'cookie-list');

                // Cookies (2nd Visit)
                if (data.second_visit && data.second_visit.cookies_retained && data.second_visit.cookies_retained.length > 0) {
                    let newCookies = [];
                    if (data.cookie_compliance && data.cookie_compliance.status === "FAIL") {
                        newCookies = data.cookie_compliance.new_cookies || [];
                    }
                    renderCookies(data.second_visit.cookies_retained, 'second-visit-cookie-list', newCookies);
                } else {
                    document.getElementById('second-visit-cookie-list').innerHTML = '<li>No cookies retained</li>';
                }

                // ==========================================
                // PIXEL & OMNIBUG VISIBILITY LOGIC
                // ==========================================

                const pixelCard = document.getElementById('pixel-card');
                const pixelDetailsCard = document.getElementById('pixel-details-card');
                const pixelDetailsList = document.getElementById('pixel-details-list');

                // 1. Omnibug / Tag Details - Show for ALL actions
                if (pixelDetailsCard) pixelDetailsCard.classList.remove('hidden');
                if (pixelDetailsList) pixelDetailsList.innerHTML = '';

                // 2. Tracking Pixels (Simple View) - Show ONLY for 'accept_all' or 'targeting_only'
                const showSimplePixels = (action === 'accept_all' || action === 'targeting_only');
                if (showSimplePixels) {
                    if (pixelCard) pixelCard.classList.remove('hidden');
                    if (pixelList) pixelList.innerHTML = '';
                } else {
                    if (pixelCard) pixelCard.classList.add('hidden');
                }

                if (data.pixels && data.pixels.length > 0) {
                    // --- Shared Helper Functions ---

                    function getPixelCategory(url) {
                        const u = url.toLowerCase();
                        if (u.includes("onetrust") || u.includes("cookielaw.org")) return "OneTrust";
                        if (u.includes("facebook.com") || u.includes("connect.facebook.net") || u.includes("fbcdn.net")) return "Facebook / Meta";
                        if (u.includes("linkedin.com") || u.includes("licdn.com") || u.includes("px.ads.linkedin.com")) return "LinkedIn";
                        if (u.includes("google") || u.includes("doubleclick") || u.includes("youtube") || u.includes("gstatic") || u.includes("googletagmanager")) return "Google / YouTube";
                        if (u.includes("twitter.com") || u.includes("t.co/") || u.includes("analytics.twitter.com") || u.includes("static.ads-twitter.com")) return "Twitter / X";
                        if (u.includes("bing.com") || u.includes("microsoft.com") || u.includes("clarity.ms")) return "Bing / Microsoft";
                        if (u.includes("amazon-adsystem") || u.includes("assoc-amazon")) return "Amazon";
                        if (u.includes("tiktok.com") || u.includes("analytics.tiktok.com")) return "TikTok";
                        if (u.includes("snapchat.com") || u.includes("sc-static.net") || u.includes("tr.snapchat.com")) return "Snapchat";
                        if (u.includes("pinterest.com") || u.includes("pinimg.com") || u.includes("ct.pinterest.com")) return "Pinterest";
                        if (u.includes("hotjar.com") || u.includes("hjjid")) return "Hotjar";
                        return "Others";
                    }

                    function decodeOmnibugData(pixel) {
                        const url = pixel.url.toLowerCase();
                        const params = pixel.params || {};
                        let provider = "Unknown", event = "Request", id = pixel.id || "-", icon = "❓";

                        if (url.includes("google-analytics.com") || url.includes("/collect")) {
                            if (params.v === '2') { provider = "Google Analytics 4"; icon = "📊"; event = params.en || "Page View"; id = params.tid || id; }
                            else { provider = "Universal Analytics"; icon = "📊"; event = params.t || "Page View"; id = params.tid || id; }
                        } else if (url.includes("facebook.com") || url.includes("tr/")) { provider = "Facebook Pixel"; icon = "👤"; event = params.ev || "PageView"; id = params.id || id; }
                        else if (url.includes("linkedin.com") || url.includes("px.ads.linkedin.com")) { provider = "LinkedIn Insight"; icon = "💼"; id = params.pid || id; event = "Conversion / Page View"; }
                        else if (url.includes("twitter.com") || url.includes("t.co")) { provider = "Twitter / X Ads"; icon = "❌"; event = "Page View"; }
                        else if (url.includes("tiktok.com")) { provider = "TikTok Pixel"; icon = "🎵"; event = "Page View"; }
                        else if (url.includes("bing") || url.includes("clarity")) { provider = "Microsoft / Clarity"; icon = "🟦"; event = "Page View"; }
                        else if (url.includes("hotjar")) { provider = "Hotjar"; icon = "🔥"; event = "Recording"; }
                        else if (url.includes("onetrust")) { provider = "OneTrust"; icon = "🛡️"; event = "Consent Update"; }

                        // Allow Unknowns to show in Omnibug for debugging, or filter if preferred
                        // if (provider === "Unknown") return null; 

                        return { provider, event, id, icon, params };
                    }

                    // --- Render Omnibug List (ALWAYS) ---
                    let hasOmnibugData = false;
                    data.pixels.forEach(pixel => {
                        const decoded = decodeOmnibugData(pixel);
                        // Filter out strictly unknown if desired, otherwise show all
                        if (decoded && decoded.provider !== "Unknown") {
                            hasOmnibugData = true;
                            const row = document.createElement('div');
                            row.className = 'omnibug-row';
                            row.innerHTML = `
                                <div class="ob-icon">${decoded.icon}</div>
                                <div class="ob-content">
                                    <div class="ob-title">${decoded.provider}</div>
                                    <div class="ob-subtitle">${decoded.event}</div>
                                </div>
                                <div class="ob-id">${decoded.id}</div>
                            `;
                            if (pixelDetailsList) pixelDetailsList.appendChild(row);
                        }
                    });

                    if (!hasOmnibugData && pixelDetailsList) {
                        pixelDetailsList.innerHTML = '<div class="empty-state">No recognized marketing tags fired.</div>';
                    }

                    // --- Render Simple Pixel List (Conditionally) ---
                    if (showSimplePixels) {
                        const categories = {
                            "OneTrust": [], "Facebook / Meta": [], "LinkedIn": [],
                            "Google / YouTube": [], "Twitter / X": [], "Bing / Microsoft": [],
                            "Amazon": [], "TikTok": [], "Snapchat": [],
                            "Pinterest": [], "Hotjar": [], "Others": []
                        };

                        data.pixels.forEach(pixel => {
                            const category = getPixelCategory(pixel.url);
                            if (categories[category]) categories[category].push(pixel);
                            else categories["Others"].push(pixel);
                        });

                        let hasSimpleContent = false;
                        for (const [catName, pixels] of Object.entries(categories)) {
                            if (pixels.length === 0) continue;
                            hasSimpleContent = true;

                            const moduleDiv = document.createElement('div');
                            moduleDiv.className = 'pixel-module';

                            const header = document.createElement('h4');
                            header.className = 'module-header';
                            header.textContent = catName;
                            moduleDiv.appendChild(header);

                            const tableHeader = document.createElement('div');
                            tableHeader.className = 'pixel-table-header';
                            tableHeader.innerHTML = `<div class="col-status">Status</div><div class="col-id">Pixel ID</div><div class="col-link">Pixel Link</div>`;
                            moduleDiv.appendChild(tableHeader);

                            pixels.forEach(pixel => {
                                const row = document.createElement('div');
                                row.className = 'pixel-row';
                                const pixelId = pixel.id ? `<span class="id-badge">${pixel.id}</span>` : '-';
                                row.innerHTML = `
                                    <div class="col-status"><span class="status-code ${pixel.status >= 200 && pixel.status < 300 ? 'success' : 'error'}">${pixel.status}</span></div>
                                    <div class="col-id">${pixelId}</div>
                                    <div class="col-link"><a href="${pixel.url}" target="_blank" title="${pixel.url}">${pixel.url}</a></div>
                                `;
                                moduleDiv.appendChild(row);
                            });
                            pixelList.appendChild(moduleDiv);
                        }

                        if (!hasSimpleContent && pixelList) {
                            pixelList.innerHTML = '<div class="empty-state">No relevant tracking pixels found.</div>';
                        }
                    }

                } else {
                    // No pixels found at all
                    if (pixelDetailsList) pixelDetailsList.innerHTML = '<div class="empty-state">No pixels captured.</div>';
                    if (showSimplePixels && pixelList) {
                        pixelList.innerHTML = '<div class="empty-state">No pixels captured.</div>';
                    }
                }

                resultContent.classList.remove('hidden');

            } else {
                throw new Error(data.error || `Server error (${response.status})`);
            }

        } catch (error) {
            console.error("Scan error:", error);
            // Show more specific error to help debugging
            errorMessage.textContent = `Scan failed: ${error.message || "Unknown error"}. Check console.`;
            errorMessage.classList.remove('hidden');
        } finally {
            loader.classList.add('hidden');
            startBtn.disabled = false;
        }
    });
});

// ==========================================
// MATRIX BACKGROUND ANIMATION
// ==========================================
(function () {
    const canvas = document.getElementById('matrix-bg');
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    let width, height;

    // Configuration
    const fontSize = 14;
    const charSet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789@#$%^&*()";

    let columns;
    let drops = [];

    // Theme Colors
    let colorText = '#0F0';
    let colorBg = 'rgba(0, 0, 0, 0.05)';

    function resize() {
        width = canvas.width = window.innerWidth;
        height = canvas.height = window.innerHeight;
        columns = Math.floor(width / fontSize);

        // Reset drops if dimensions change significantly or init
        if (drops.length !== columns) {
            drops = [];
            for (let i = 0; i < columns; i++) {
                drops[i] = Math.random() * -100; // Start above screen randomly
            }
        }
    }

    function updateTheme() {
        const isDark = document.documentElement.getAttribute('data-theme') === 'dark';

        if (isDark) {
            // Dark Mode: Classic Matrix Green
            colorText = '#00FF41'; // Bright Matrix Green
            // Background is technically handled by the fade effect, but we base it on document bg
            // We use a very transparent black to create the trail effect
            colorBg = 'rgba(15, 23, 42, 0.1)'; // slate-900 with alpha
        } else {
            // Light Mode: Subtle Tech Blue/Grey
            colorText = '#3b82f6'; // Primary Blue
            colorBg = 'rgba(248, 250, 252, 0.1)'; // slate-50 with alpha
        }
    }

    function draw() {
        // Semi-transparent fill to create trail effect
        // Use current theme background color with opacity for trails
        ctx.fillStyle = colorBg;
        ctx.fillRect(0, 0, width, height);

        ctx.fillStyle = colorText;
        ctx.font = `${fontSize}px monospace`;

        for (let i = 0; i < drops.length; i++) {
            const text = charSet[Math.floor(Math.random() * charSet.length)];
            const x = i * fontSize;
            const y = drops[i] * fontSize;

            // randomness to drop some drops faster or skip frames to look more organic
            ctx.fillText(text, x, y);

            if (y > height && Math.random() > 0.975) {
                drops[i] = 0;
            }

            drops[i]++;
        }
        requestAnimationFrame(draw);
    }

    // Init
    window.addEventListener('resize', resize);
    resize();
    updateTheme();

    // Watch for theme changes
    const observer = new MutationObserver((mutations) => {
        mutations.forEach((mutation) => {
            if (mutation.type === 'attributes' && mutation.attributeName === 'data-theme') {
                updateTheme();
            }
        });
    });
    observer.observe(document.documentElement, { attributes: true });

    // Start animation loop
    draw();

})();

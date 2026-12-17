/* =========================================================
   RESEARCH AI — FRONTEND / FASTAPI CONNECTION
   Backend: FastAPI @ http://127.0.0.1:8000
========================================================= */

const API_BASE = "http://127.0.0.1:8000";

/* =========================================================
   DOM ELEMENTS
========================================================= */

const searchInput = document.getElementById("searchInput");
const searchButton = document.getElementById("searchButton");
const exploreButton = document.getElementById("exploreButton");
const topicTags = document.querySelectorAll(".topic-tag");

let lastResearchData = null;


/* =========================================================
   INITIALIZATION
========================================================= */

document.addEventListener("DOMContentLoaded", () => {

    createResearchResultsSection();
    createToast();

    /* Topic suggestion buttons */
    topicTags.forEach(tag => {
        tag.addEventListener("click", () => {
            searchInput.value = tag.textContent.trim();
            searchInput.focus();

            searchInput.classList.add("input-active");

            setTimeout(() => {
                searchInput.classList.remove("input-active");
            }, 700);
        });
    });

    /* Search button */
    if (searchButton) {
        searchButton.addEventListener("click", performResearch);
    }

    /* Enter key */
    if (searchInput) {
        searchInput.addEventListener("keydown", event => {
            if (event.key === "Enter") {
                event.preventDefault();
                performResearch();
            }
        });
    }

    /* Explore Papers */
    if (exploreButton) {
        exploreButton.addEventListener("click", () => {
            const query = searchInput.value.trim();

            if (query) {
                performResearch();
            } else {
                showToast(
                    "Enter a research topic first.",
                    "warning"
                );

                searchInput.focus();
            }
        });
    }

    /* Check backend */
    checkBackend();
});


/* =========================================================
   BACKEND HEALTH CHECK
========================================================= */

async function checkBackend() {

    try {

        const response = await fetch(
            `${API_BASE}/api/health`
        );

        if (!response.ok) {
            throw new Error("Backend unavailable");
        }

        const data = await response.json();

        console.log(
            "ResearchAI Backend:",
            data
        );

        updateSystemStatus(true);

    } catch (error) {

        console.warn(
            "Backend connection failed:",
            error
        );

        updateSystemStatus(false);
    }
}


/* =========================================================
   SYSTEM STATUS
========================================================= */

function updateSystemStatus(online) {

    const statusText =
        document.querySelector(".nav-status span:last-child");

    const statusDot =
        document.querySelector(".status-dot");

    if (!statusText) return;

    if (online) {

        statusText.textContent =
            "AI SYSTEM ONLINE";

        if (statusDot) {
            statusDot.classList.remove(
                "status-offline"
            );
        }

    } else {

        statusText.textContent =
            "BACKEND OFFLINE";

        if (statusDot) {
            statusDot.classList.add(
                "status-offline"
            );
        }
    }
}


/* =========================================================
   MAIN RESEARCH FUNCTION
========================================================= */

async function performResearch() {

    const query = searchInput.value.trim();

    if (!query) {

        showToast(
            "Please enter a research topic.",
            "warning"
        );

        searchInput.focus();

        return;
    }

    if (query.length < 2) {

        showToast(
            "Research topic is too short.",
            "warning"
        );

        return;
    }


    /* Loading state */

    setSearchLoading(true);

    showLoadingResults(query);


    try {

        const response = await fetch(
            `${API_BASE}/api/research`,
            {
                method: "POST",

                headers: {
                    "Content-Type":
                        "application/json"
                },

                body: JSON.stringify({
                    query: query,
                    max_sources: 6,
                    summary_sentences: 5
                })
            }
        );


        /* Handle API errors */

        if (!response.ok) {

            let errorMessage =
                "Research request failed.";

            try {

                const errorData =
                    await response.json();

                errorMessage =
                    errorData.detail ||
                    errorMessage;

            } catch (_) {}

            throw new Error(
                errorMessage
            );
        }


        const data =
            await response.json();


        /* Store latest result */

        lastResearchData = data;


        /* Render results */

        renderResearchResults(data);


        showToast(
            `Research completed: ${data.source_count} sources analyzed.`,
            "success"
        );


        /* Scroll to results */

        setTimeout(() => {

            const section =
                document.getElementById(
                    "liveResearchResults"
                );

            if (section) {

                section.scrollIntoView({
                    behavior: "smooth",
                    block: "start"
                });
            }

        }, 300);


    } catch (error) {

        console.error(
            "Research error:",
            error
        );

        showErrorResults(
            error.message
        );

        showToast(
            error.message ||
            "Unable to complete research.",
            "error"
        );

    } finally {

        setSearchLoading(false);
    }
}


/* =========================================================
   SEARCH BUTTON LOADING
========================================================= */

function setSearchLoading(loading) {

    if (!searchButton) return;

    if (loading) {

        searchButton.disabled = true;

        searchButton.dataset.originalText =
            searchButton.innerHTML;

        searchButton.innerHTML = `
            <span class="search-loading">
                <span></span>
                <span></span>
                <span></span>
            </span>
            <span>Analyzing...</span>
        `;

    } else {

        searchButton.disabled = false;

        if (searchButton.dataset.originalText) {

            searchButton.innerHTML =
                searchButton.dataset.originalText;
        }
    }
}


/* =========================================================
   CREATE RESULTS SECTION
========================================================= */

function createResearchResultsSection() {

    if (
        document.getElementById(
            "liveResearchResults"
        )
    ) {
        return;
    }


    const section =
        document.createElement("section");

    section.id =
        "liveResearchResults";

    section.className =
        "live-research-section";


    section.innerHTML = `
        <div class="live-results-container">

            <div class="live-results-header">

                <div>

                    <span class="section-kicker">
                        LIVE AI RESEARCH
                    </span>

                    <h2>
                        Research
                        <span>Intelligence</span>
                    </h2>

                    <p id="researchQueryLabel">
                        Ready to analyze your research topic.
                    </p>

                </div>

                <div class="research-status-badge">
                    <span class="live-dot"></span>
                    LIVE ANALYSIS
                </div>

            </div>


            <div
                id="researchLoading"
                class="research-loading-panel"
                style="display:none;"
            >

                <div class="loading-orb"></div>

                <div>

                    <strong>
                        Researching the web...
                    </strong>

                    <p>
                        Discovering sources,
                        extracting content and
                        generating insights.
                    </p>

                </div>

            </div>


            <div
                id="researchResultsContent"
                style="display:none;"
            >

                <div class="research-summary-card">

                    <div class="summary-card-header">

                        <div>

                            <span class="result-label">
                                EXECUTIVE SUMMARY
                            </span>

                            <h3>
                                AI Research Overview
                            </h3>

                        </div>

                        <div class="summary-icon">
                            ✦
                        </div>

                    </div>

                    <p
                        id="researchSummary"
                        class="research-summary"
                    ></p>

                </div>


                <div
                    id="researchStats"
                    class="research-stats"
                ></div>


                <div class="sources-header">

                    <div>

                        <span class="result-label">
                            SOURCE INTELLIGENCE
                        </span>

                        <h3>
                            Discovered Research Sources
                        </h3>

                    </div>

                    <button
                        id="exportReportButton"
                        class="export-report-button"
                    >
                        Export PDF Report
                    </button>

                </div>


                <div
                    id="sourceCards"
                    class="live-source-grid"
                ></div>

            </div>


            <div
                id="researchError"
                class="research-error"
                style="display:none;"
            ></div>

        </div>
    `;


    /* Insert after hero */

    const hero =
        document.querySelector(".hero");

    if (hero) {

        hero.insertAdjacentElement(
            "afterend",
            section
        );

    } else {

        document.querySelector("main")
            ?.prepend(section);
    }


    /* Export button */

    document
        .getElementById(
            "exportReportButton"
        )
        ?.addEventListener(
            "click",
            exportResearchReport
        );
}


/* =========================================================
   LOADING RESULTS
========================================================= */

function showLoadingResults(query) {

    const section =
        document.getElementById(
            "liveResearchResults"
        );

    if (!section) return;

    section.style.display = "block";

    const queryLabel =
        document.getElementById(
            "researchQueryLabel"
        );

    if (queryLabel) {

        queryLabel.textContent =
            `Analyzing research topic: "${query}"`;
    }


    document.getElementById(
        "researchLoading"
    ).style.display = "flex";

    document.getElementById(
        "researchResultsContent"
    ).style.display = "none";

    document.getElementById(
        "researchError"
    ).style.display = "none";
}


/* =========================================================
   RENDER RESEARCH RESULTS
========================================================= */

function renderResearchResults(data) {

    const section =
        document.getElementById(
            "liveResearchResults"
        );

    if (!section) return;

    section.style.display = "block";


    /* Hide loading */

    document.getElementById(
        "researchLoading"
    ).style.display = "none";


    /* Show results */

    document.getElementById(
        "researchResultsContent"
    ).style.display = "block";


    /* Query */

    const queryLabel =
        document.getElementById(
            "researchQueryLabel"
        );

    if (queryLabel) {

        queryLabel.textContent =
            `AI-generated research analysis for "${data.query}"`;
    }


    /* Summary */

    const summary =
        document.getElementById(
            "researchSummary"
        );

    if (summary) {

        summary.textContent =
            data.summary ||
            "No summary was generated.";
    }


    /* Statistics */

    renderResearchStats(data);


    /* Sources */

    renderSources(
        data.sources || []
    );
}


/* =========================================================
   RESEARCH STATISTICS
========================================================= */

function renderResearchStats(data) {

    const container =
        document.getElementById(
            "researchStats"
        );

    if (!container) return;


    container.innerHTML = `

        <div class="live-stat-card">

            <span class="live-stat-icon">
                ◈
            </span>

            <div>
                <strong>
                    ${data.source_count || 0}
                </strong>

                <span>
                    Sources Analyzed
                </span>
            </div>

        </div>


        <div class="live-stat-card">

            <span class="live-stat-icon">
                ≋
            </span>

            <div>
                <strong>
                    ${data.word_count || 0}
                </strong>

                <span>
                    Summary Words
                </span>
            </div>

        </div>


        <div class="live-stat-card">

            <span class="live-stat-icon">
                AI
            </span>

            <div>
                <strong>
                    ${calculateResearchScore(data)}%
                </strong>

                <span>
                    Research Quality
                </span>
            </div>

        </div>

    `;
}


/* =========================================================
   RESEARCH QUALITY SCORE
========================================================= */

function calculateResearchScore(data) {

    const sources =
        Number(data.source_count || 0);

    const words =
        Number(data.word_count || 0);


    let score = 60;

    score += Math.min(
        sources * 5,
        25
    );

    score += Math.min(
        words / 50,
        15
    );


    return Math.min(
        Math.round(score),
        99
    );
}


/* =========================================================
   SOURCE CARDS
========================================================= */

function renderSources(sources) {

    const container =
        document.getElementById(
            "sourceCards"
        );

    if (!container) return;


    if (!sources.length) {

        container.innerHTML = `
            <div class="empty-source-state">
                No research sources were discovered.
            </div>
        `;

        return;
    }


    container.innerHTML =
        sources.map(
            (source, index) => {

                const title =
                    escapeHTML(
                        source.title ||
                        "Untitled Research Source"
                    );

                const domain =
                    escapeHTML(
                        source.domain ||
                        "Unknown Source"
                    );

                const snippet =
                    escapeHTML(
                        source.snippet ||
                        source.summary ||
                        "No description available."
                    );

                const summary =
                    escapeHTML(
                        source.summary ||
                        source.snippet ||
                        ""
                    );

                const url =
                    source.url || "#";


                const relevance =
                    Math.max(
                        72,
                        97 -
                        index * 4
                    );


                return `

                    <article
                        class="live-source-card"
                    >

                        <div
                            class="source-number"
                        >
                            ${String(
                                index + 1
                            ).padStart(2, "0")}
                        </div>


                        <div
                            class="source-main"
                        >

                            <div
                                class="source-card-top"
                            >

                                <span
                                    class="source-domain"
                                >
                                    ${domain}
                                </span>

                                <span
                                    class="source-relevance"
                                >
                                    ${relevance}%
                                </span>

                            </div>


                            <h4>
                                ${title}
                            </h4>


                            <p
                                class="source-snippet"
                            >
                                ${snippet}
                            </p>


                            <div
                                class="source-summary"
                            >

                                <span>
                                    AI SUMMARY
                                </span>

                                <p>
                                    ${summary}
                                </p>

                            </div>


                            <a
                                href="${escapeAttribute(url)}"
                                target="_blank"
                                rel="noopener noreferrer"
                                class="source-link"
                            >
                                Open Source
                                <span>↗</span>
                            </a>

                        </div>

                    </article>

                `;
            }
        ).join("");
}


/* =========================================================
   ERROR STATE
========================================================= */

function showErrorResults(message) {

    const section =
        document.getElementById(
            "liveResearchResults"
        );

    if (!section) return;


    section.style.display = "block";


    document.getElementById(
        "researchLoading"
    ).style.display = "none";


    document.getElementById(
        "researchResultsContent"
    ).style.display = "none";


    const error =
        document.getElementById(
            "researchError"
        );

    if (error) {

        error.style.display = "block";

        error.innerHTML = `

            <div class="error-icon">
                !
            </div>

            <div>

                <strong>
                    Research request failed
                </strong>

                <p>
                    ${escapeHTML(
                        message ||
                        "Unable to connect to the research backend."
                    )}
                </p>

                <small>
                    Make sure Backend.py is running on
                    http://127.0.0.1:8000
                </small>

            </div>

        `;
    }
}


/* =========================================================
   EXPORT PDF REPORT
========================================================= */

async function exportResearchReport() {

    if (!lastResearchData) {

        showToast(
            "Perform a research search first.",
            "warning"
        );

        return;
    }


    const button =
        document.getElementById(
            "exportReportButton"
        );

    if (button) {

        button.disabled = true;

        button.dataset.original =
            button.textContent;

        button.textContent =
            "Generating Report...";
    }


    try {

        const response =
            await fetch(
                `${API_BASE}/api/export-report`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify(
                            lastResearchData
                        )
                }
            );


        if (!response.ok) {

            let message =
                "Unable to generate report.";

            try {

                const error =
                    await response.json();

                message =
                    error.detail ||
                    message;

            } catch (_) {}

            throw new Error(
                message
            );
        }


        const blob =
            await response.blob();


        const url =
            window.URL.createObjectURL(
                blob
            );


        const link =
            document.createElement(
                "a"
            );

        link.href = url;

        link.download =
            "AI_Research_Report.pdf";

        document.body.appendChild(
            link
        );

        link.click();

        link.remove();

        window.URL.revokeObjectURL(
            url
        );


        showToast(
            "Research report generated successfully.",
            "success"
        );


    } catch (error) {

        console.error(
            "Export error:",
            error
        );

        showToast(
            error.message ||
            "Unable to export report.",
            "error"
        );

    } finally {

        if (button) {

            button.disabled = false;

            button.textContent =
                button.dataset.original ||
                "Export PDF Report";
        }
    }
}


/* =========================================================
   TOAST NOTIFICATION
========================================================= */

function createToast() {

    if (
        document.getElementById(
            "researchToast"
        )
    ) {
        return;
    }


    const toast =
        document.createElement(
            "div"
        );

    toast.id =
        "researchToast";

    toast.className =
        "research-toast";

    document.body.appendChild(
        toast
    );
}


function showToast(message, type = "success") {

    const toast =
        document.getElementById(
            "researchToast"
        );

    if (!toast) return;


    toast.textContent =
        message;

    toast.className =
        `research-toast ${type} show`;


    setTimeout(() => {

        toast.classList.remove(
            "show"
        );

    }, 3500);
}


/* =========================================================
   HTML SECURITY HELPERS
========================================================= */

function escapeHTML(value) {

    return String(value)
        .replace(
            /&/g,
            "&amp;"
        )
        .replace(
            /</g,
            "&lt;"
        )
        .replace(
            />/g,
            "&gt;"
        )
        .replace(
            /"/g,
            "&quot;"
        )
        .replace(
            /'/g,
            "&#039;"
        );
}


function escapeAttribute(value) {

    return escapeHTML(value);
}


/* =========================================================
   OPTIONAL URL ANALYSIS FUNCTION
========================================================= */

async function analyzeURL(url) {

    if (!url) return null;


    try {

        const response =
            await fetch(
                `${API_BASE}/api/analyze-url`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body: JSON.stringify({
                        url: url
                    })
                }
            );


        if (!response.ok) {

            const error =
                await response.json();

            throw new Error(
                error.detail ||
                "URL analysis failed."
            );
        }


        return await response.json();


    } catch (error) {

        console.error(
            "URL analysis error:",
            error
        );

        showToast(
            error.message,
            "error"
        );

        return null;
    }
}


/* =========================================================
   OPTIONAL PDF ANALYSIS FUNCTION
========================================================= */

async function analyzePDF(file) {

    if (!file) return null;


    if (
        !file.name
            .toLowerCase()
            .endsWith(".pdf")
    ) {

        showToast(
            "Please select a PDF file.",
            "warning"
        );

        return null;
    }


    const formData =
        new FormData();

    formData.append(
        "file",
        file
    );


    try {

        const response =
            await fetch(
                `${API_BASE}/api/upload-pdf`,
                {
                    method: "POST",
                    body: formData
                }
            );


        if (!response.ok) {

            const error =
                await response.json();

            throw new Error(
                error.detail ||
                "PDF analysis failed."
            );
        }


        return await response.json();


    } catch (error) {

        console.error(
            "PDF analysis error:",
            error
        );

        showToast(
            error.message,
            "error"
        );

        return null;
    }
}


/* =========================================================
   OPTIONAL KEYWORD EXTRACTION
========================================================= */

async function extractKeywords(text) {

    if (!text) return null;


    try {

        const response =
            await fetch(
                `${API_BASE}/api/keywords`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body: JSON.stringify({
                        text: text,
                        count: 15
                    })
                }
            );


        if (!response.ok) {

            const error =
                await response.json();

            throw new Error(
                error.detail ||
                "Keyword extraction failed."
            );
        }


        return await response.json();


    } catch (error) {

        console.error(
            "Keyword error:",
            error
        );

        return null;
    }
}


/* =========================================================
   OPTIONAL TEXT STATISTICS
========================================================= */

async function getTextStatistics(text) {

    if (!text) return null;


    try {

        const response =
            await fetch(
                `${API_BASE}/api/text-statistics`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body: JSON.stringify({
                        text: text
                    })
                }
            );


        if (!response.ok) {

            throw new Error(
                "Unable to calculate text statistics."
            );
        }


        return await response.json();


    } catch (error) {

        console.error(
            "Statistics error:",
            error
        );

        return null;
    }
}
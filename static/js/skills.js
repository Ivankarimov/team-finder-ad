(function () {
    document.addEventListener("DOMContentLoaded", () => {
        const container = document.getElementById("skills-container");

        if (!container) return;

        const userId = container.dataset.userId;
        const projectId = container.dataset.projectId;

        if (!userId && !projectId) return;

        const addBtn = document.getElementById("add-skill-btn");
        const inputWrapper = document.getElementById("skill-input-wrapper");
        const input = document.getElementById("skill-input");
        const suggestions = document.getElementById("skill-suggestions");
        const errorElement = document.getElementById("skill-error");

        if (!addBtn || !inputWrapper || !input || !suggestions) {
            return;
        }

        const baseUrl = userId
            ? `/users/${userId}/skills/`
            : `/projects/${projectId}/skills/`;

        const skillsUrl = userId
            ? "/users/skills/"
            : "/projects/skills/";

        const addUrl = `${baseUrl}add/`;

        const removeUrl = (skillId) =>
            `${baseUrl}${skillId}/remove/`;

        let timer = null;
        let searchController = null;
        let busy = false;

        function getCookie(name) {
            const cookies = document.cookie.split(";");

            for (const cookie of cookies) {
                const value = cookie.trim();

                if (value.startsWith(`${name}=`)) {
                    return decodeURIComponent(
                        value.substring(name.length + 1)
                    );
                }
            }

            return null;
        }

        function getCsrfToken() {
            const csrfInput = document.querySelector(
                'input[name="csrfmiddlewaretoken"]'
            );

            return csrfInput?.value || getCookie("csrftoken");
        }

        function showError(message) {
            if (errorElement) {
                errorElement.textContent = message;
                errorElement.hidden = false;
            } else {
                console.error(message);
            }
        }

        function clearError() {
            if (errorElement) {
                errorElement.textContent = "";
                errorElement.hidden = true;
            }
        }

        function clearSuggestions() {
            suggestions.replaceChildren();
            suggestions.classList.add("hidden");
        }

        function cancelSearch() {
            clearTimeout(timer);

            if (searchController) {
                searchController.abort();
                searchController = null;
            }
        }

        function hideInput() {
            cancelSearch();
            clearSuggestions();

            inputWrapper.classList.add("hidden");
            addBtn.classList.remove("hidden");
            input.value = "";
        }

        function updateEmptyState() {
            const empty = container.querySelector(".skill-empty");
            const chips = container.querySelectorAll(".skill-chip");

            if (chips.length > 0) {
                empty?.remove();
                return;
            }

            if (!empty) {
                const message = document.createElement("span");

                message.className = "skill-empty";
                message.textContent = "Навыки не указаны";

                container.insertBefore(message, addBtn);
            }
        }

        function appendChip(id, name) {
            const existing = Array.from(
                container.querySelectorAll(".skill-chip")
            ).some((chip) => chip.dataset.id === String(id));

            if (existing) return;

            const chip = document.createElement("span");

            chip.className = "skill-chip";
            chip.dataset.id = id;

            chip.appendChild(
                document.createTextNode(`${name} `)
            );

            const removeBtn = document.createElement("button");

            removeBtn.type = "button";
            removeBtn.className = "remove-skill-btn";
            removeBtn.setAttribute("aria-label", "Удалить");
            removeBtn.title = "Удалить";
            removeBtn.textContent = "×";

            chip.appendChild(removeBtn);

            container.insertBefore(chip, addBtn);

            updateEmptyState();
        }

        async function postJson(url, data) {
            const options = {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": getCsrfToken(),
                },
            };

            if (data !== undefined) {
                options.body = JSON.stringify(data);
            }

            const response = await fetch(url, options);

            let result = {};

            try {
                result = await response.json();
            } catch {
                if (!response.ok) {
                    throw new Error(
                        `Ошибка запроса: ${response.status}`
                    );
                }
            }

            if (!response.ok) {
                throw new Error(
                    result.error || "Не удалось выполнить операцию."
                );
            }

            return result;
        }

        async function addSkill(data) {
            if (busy) return;

            busy = true;
            input.disabled = true;

            cancelSearch();
            clearError();

            try {
                const skill = await postJson(addUrl, data);

                appendChip(
                    skill.id ?? skill.skill_id,
                    skill.name
                );

                hideInput();
            } catch (error) {
                showError(error.message);
            } finally {
                busy = false;
                input.disabled = false;

                if (!inputWrapper.classList.contains("hidden")) {
                    input.focus();
                }
            }
        }

        async function loadSuggestions(query) {
            const controller = new AbortController();

            searchController = controller;

            try {
                const response = await fetch(
                    `${skillsUrl}?q=${encodeURIComponent(query)}`,
                    {
                        signal: controller.signal,
                        credentials: "same-origin",
                    }
                );

                if (!response.ok) {
                    throw new Error(
                        "Не удалось загрузить список навыков."
                    );
                }

                const data = await response.json();

                if (
                    controller.signal.aborted ||
                    input.value.trim() !== query ||
                    inputWrapper.classList.contains("hidden")
                ) {
                    return;
                }

                suggestions.replaceChildren();

                for (const skill of data) {
                    const item = document.createElement("li");

                    item.textContent = skill.name;
                    item.dataset.id = skill.id;
                    item.className = "suggestion-item";

                    suggestions.appendChild(item);
                }

                const exactMatch = data.some(
                    (skill) =>
                        skill.name.toLowerCase() === query.toLowerCase()
                );

                if (!exactMatch) {
                    const item = document.createElement("li");

                    item.textContent = `Создать «${query}»`;
                    item.dataset.name = query;
                    item.className = "create-new";

                    suggestions.appendChild(item);
                }

                suggestions.classList.remove("hidden");
            } catch (error) {
                if (error.name !== "AbortError") {
                    showError(error.message);
                }
            } finally {
                if (searchController === controller) {
                    searchController = null;
                }
            }
        }

        addBtn.addEventListener("click", () => {
            clearError();
            clearSuggestions();

            addBtn.classList.add("hidden");
            inputWrapper.classList.remove("hidden");

            input.value = "";
            input.focus();
        });

        input.addEventListener("input", () => {
            const query = input.value.trim();

            cancelSearch();
            clearSuggestions();
            clearError();

            if (!query) return;

            timer = setTimeout(
                () => loadSuggestions(query),
                200
            );
        });

        suggestions.addEventListener("mousedown", async (event) => {
            const item = event.target.closest("li");

            if (!item) return;

            event.preventDefault();

            if (item.dataset.id) {
                await addSkill({
                    skill_id: Number(item.dataset.id),
                });
            } else if (item.dataset.name) {
                await addSkill({
                    name: item.dataset.name,
                });
            }
        });

        input.addEventListener("keydown", async (event) => {
            if (event.key === "Escape") {
                if (!busy) {
                    hideInput();
                }

                return;
            }

            if (event.key !== "Enter") return;

            event.preventDefault();

            const query = input.value.trim();

            if (!query || busy) return;

            const exactMatch = Array.from(
                suggestions.querySelectorAll("li[data-id]")
            ).find(
                (item) =>
                    item.textContent.toLowerCase() === query.toLowerCase()
            );

            if (exactMatch) {
                await addSkill({
                    skill_id: Number(exactMatch.dataset.id),
                });
            } else {
                await addSkill({
                    name: query,
                });
            }
        });

        input.addEventListener("blur", () => {
            if (!busy) {
                hideInput();
            }
        });

        container.addEventListener("click", async (event) => {
            const button = event.target.closest(".remove-skill-btn");

            if (!button || busy) return;

            const chip = button.closest(".skill-chip");

            if (!chip) return;

            busy = true;
            button.disabled = true;

            clearError();

            try {
                await postJson(
                    removeUrl(chip.dataset.id)
                );

                chip.remove();

                updateEmptyState();
            } catch (error) {
                showError(error.message);
            } finally {
                busy = false;
                button.disabled = false;
            }
        });

        updateEmptyState();
    });
})();

(() => {
    document.querySelectorAll("[data-test-selector]").forEach((container) => {
        const planSelect = container.querySelector("[data-test-plan]");
        const caseSelect = container.querySelector("[data-test-case]");
        const openPlanLink = container.querySelector("[data-open-test-plan]");
        const openCaseLink = container.querySelector("[data-open-test-case]");

        if (!planSelect || !caseSelect || !openPlanLink || !openCaseLink) {
            return;
        }

        const defaultPlanUrl = openPlanLink.href;
        const placeholder = caseSelect.options[0];

        const updatePlanLink = () => {
            const selectedPlan = planSelect.options[planSelect.selectedIndex];
            openPlanLink.href = selectedPlan.dataset.casesUrl || defaultPlanUrl;
        };

        const updateCaseOptions = () => {
            const planId = planSelect.value;
            let caseCount = 0;

            for (let index = 1; index < caseSelect.options.length; index += 1) {
                const option = caseSelect.options[index];
                const belongsToPlan = Boolean(planId) && option.dataset.planId === planId;
                option.hidden = !belongsToPlan;
                option.disabled = !belongsToPlan;
                if (belongsToPlan) {
                    caseCount += 1;
                }
            }

            placeholder.textContent = !planId
                ? "Selecione um plano primeiro"
                : caseCount
                    ? "Selecione um caso de teste"
                    : "Este plano ainda não possui casos";
            caseSelect.value = "";
            caseSelect.disabled = !planId || caseCount === 0;
            openCaseLink.href = "#";
            openCaseLink.setAttribute("aria-disabled", "true");
            openCaseLink.setAttribute("tabindex", "-1");
        };

        planSelect.addEventListener("change", () => {
            updatePlanLink();
            updateCaseOptions();
        });

        caseSelect.addEventListener("change", () => {
            const selectedCase = caseSelect.options[caseSelect.selectedIndex];
            if (selectedCase.dataset.caseUrl) {
                openCaseLink.href = selectedCase.dataset.caseUrl;
                openCaseLink.setAttribute("aria-disabled", "false");
                openCaseLink.removeAttribute("tabindex");
            }
        });

        openCaseLink.addEventListener("click", (event) => {
            if (openCaseLink.getAttribute("aria-disabled") === "true") {
                event.preventDefault();
            }
        });
    });
})();

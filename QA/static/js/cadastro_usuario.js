(() => {
    const dialog = document.querySelector("[data-time-dialog]");
    const openButton = document.querySelector("[data-open-time-dialog]");
    const form = document.querySelector("[data-time-form]");
    const select = document.querySelector('select[name="time"]');
    const status = document.querySelector("[data-time-status]");
    const errorBox = document.querySelector("[data-time-error]");

    if (!dialog || !openButton || !form || !select || !status || !errorBox) {
        return;
    }

    const submitButton = form.querySelector('button[type="submit"]');

    const closeDialog = () => dialog.close();

    openButton.addEventListener("click", () => {
        errorBox.hidden = true;
        errorBox.textContent = "";
        dialog.showModal();
        dialog.querySelector('[name="nome"]').focus();
    });

    dialog.querySelectorAll("[data-close-time-dialog]").forEach((button) => {
        button.addEventListener("click", closeDialog);
    });

    dialog.addEventListener("click", (event) => {
        if (event.target === dialog) {
            closeDialog();
        }
    });

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        errorBox.hidden = true;
        errorBox.textContent = "";
        submitButton.disabled = true;
        submitButton.textContent = "Salvando...";

        try {
            let response;
            try {
                response = await fetch(form.action, {
                    method: "POST",
                    body: new FormData(form),
                    headers: {
                        "X-Requested-With": "XMLHttpRequest",
                        Accept: "application/json",
                    },
                });
            } catch (error) {
                console.error("Falha ao enviar o cadastro do time.", error);
                errorBox.textContent = "Não foi possível conectar. Tente novamente.";
                errorBox.hidden = false;
                return;
            }

            let result;
            try {
                result = await response.json();
            } catch (error) {
                console.error("Resposta inválida ao cadastrar o time.", error);
                errorBox.textContent = "O servidor retornou uma resposta inválida.";
                errorBox.hidden = false;
                return;
            }

            if (!response.ok || !result.success) {
                const errors = Object.values(result.errors || {}).flat();
                errorBox.textContent = errors.join(" ") || "Não foi possível cadastrar o time.";
                errorBox.hidden = false;
                return;
            }

            const option = new Option(result.time.nome, result.time.codigo, true, true);
            select.add(option);
            status.textContent = `Time "${result.time.nome}" adicionado e selecionado.`;
            form.reset();
            closeDialog();
        } finally {
            submitButton.disabled = false;
            submitButton.textContent = "Salvar time";
        }
    });
})();

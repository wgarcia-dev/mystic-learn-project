(function () {
  "use strict";

  function initialize(scope) {
    const builder = scope.querySelector("#quiz-builder");
    const editor = builder?.closest("[data-quiz-editor], form") || scope;
    const generatedField = builder?.closest("form")?.querySelector("#questions-json");
    const addQuestionButton = editor.querySelector("#add-question");
    if (
      !builder ||
      !generatedField ||
      !addQuestionButton ||
      builder.dataset.quizBuilderInitialized
    )
      return;
    builder.dataset.quizBuilderInitialized = "true";

    let state = [];
    try {
      const initialData =
        editor.querySelector("#quiz-initial-data") ||
        document.getElementById("quiz-initial-data");
      state = JSON.parse(generatedField.value || initialData?.textContent || "[]");
    } catch (_error) {
      state = [];
    }
    if (!Array.isArray(state)) state = [];

    state.forEach(function (question) {
      if (!Array.isArray(question.choices) || question.choices.length < 2) {
        question.choices = ["", ""];
      }
      if (!Array.isArray(question.correct)) {
        question.correct = Number.isInteger(question.correct)
          ? [question.correct]
          : [0];
      }
      question.correct = question.correct.filter(
        (index) => index >= 0 && index < question.choices.length,
      );
      if (!question.correct.length) question.correct = [0];
    });

    function sync() {
      const maximum = editor.querySelector("[data-quiz-maximum]");
      const points =
        Number(
          builder.closest("form")?.querySelector('[name="maximum_points"]')?.value,
        ) || state.length;
      if (maximum)
        maximum.textContent = `${state.length} ${state.length === 1 ? "pregunta" : "preguntas"} · ${points} puntos en total${state.length ? ` · ${new Intl.NumberFormat("es", { maximumFractionDigits: 2 }).format(points / state.length)} por pregunta` : ""}`;
      generatedField.value = JSON.stringify(
        state.map((question) => ({
          id: question.id || null,
          text: question.text,
          choices: question.choices,
          correct: question.correct,
          image: question.image || "",
          video: question.video || "",
          attachment: question.attachment || "",
        })),
      );
    }

    builder
      .closest("form")
      ?.querySelector('[name="maximum_points"]')
      ?.addEventListener("input", sync);

    function actionButton(action, label, questionIndex, choiceIndex) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "quiz-editor__remove";
      button.textContent = label;
      button.dataset.quizAction = action;
      button.dataset.questionIndex = String(questionIndex);
      if (choiceIndex !== undefined) button.dataset.choiceIndex = String(choiceIndex);
      return button;
    }

    function renderChoice(question, questionIndex, choiceIndex) {
      const row = document.createElement("div");
      row.className = "quiz-editor__choice";

      const correct = document.createElement("input");
      correct.type = "checkbox";
      correct.checked = question.correct.includes(choiceIndex);
      correct.dataset.quizField = "correct";
      correct.dataset.questionIndex = String(questionIndex);
      correct.dataset.choiceIndex = String(choiceIndex);
      correct.setAttribute(
        "aria-label",
        `Marcar opción ${choiceIndex + 1} como respuesta correcta`,
      );

      const input = document.createElement("input");
      input.type = "text";
      input.className = "quiz-editor__choice-text";
      input.value = question.choices[choiceIndex] || "";
      input.placeholder = "Opción…";
      input.dataset.quizField = "choice";
      input.dataset.questionIndex = String(questionIndex);
      input.dataset.choiceIndex = String(choiceIndex);
      input.setAttribute("aria-label", `Opción ${choiceIndex + 1}`);

      const remove = actionButton(
        "remove-choice",
        "Quitar",
        questionIndex,
        choiceIndex,
      );
      remove.hidden = question.choices.length <= 2;

      row.append(correct, input, remove);
      return row;
    }

    function renderMedia(question, questionIndex) {
      const details = document.createElement("details");
      details.className = "quiz-editor__media";
      details.open = Boolean(question.mediaOpen);
      details.addEventListener("toggle", () => { question.mediaOpen = details.open; });
      const summary = document.createElement("summary");
      summary.textContent = "Adjuntos de la pregunta";
      const grid = document.createElement("div");
      details.append(summary, grid);
      const specs = [
        ["image", "Imagen", "image/*"],
        ["video", "Video MP4/WebM", "video/mp4,video/webm"],
        [
          "attachment",
          "Archivo",
          ".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt,.md,.csv,.py,.java,.c,.cpp,.cs,.go,.rs,.sql,.json,.zip,.rar,.7z,.js,.ipynb",
        ],
      ];
      specs.forEach(function ([field, label, accept]) {
        const wrapper = document.createElement("label");
        wrapper.append(document.createTextNode(`${label} (opcional)`));

        const input = document.createElement("input");
        input.type = "file";
        input.accept = accept;
        input.name = `q_${field}_${questionIndex}`;
        input.className = "mt-2 block w-full text-xs";
        input.dataset.quizField = "media";
        input.dataset.mediaField = field;
        input.dataset.questionIndex = String(questionIndex);
        const pendingKey = `${field}File`;
        if (question[pendingKey] && typeof DataTransfer !== "undefined") {
          const transfer = new DataTransfer();
          transfer.items.add(question[pendingKey]);
          input.files = transfer.files;
        }
        wrapper.append(input);

        if (question[field]) {
          const current = document.createElement("span");
          current.className = "mt-2 block truncate text-neon-400";
          current.textContent = `Actual: ${question[field].split("/").pop()}`;
          wrapper.append(current);
        }
        grid.append(wrapper);
      });
      return details;
    }

    function renderQuestion(question, questionIndex) {
      const card = document.createElement("section");
      card.className = "quiz-editor__question";

      const heading = document.createElement("div");
      heading.className = "flex items-center justify-between gap-3";
      const label = document.createElement("h3");
      label.textContent = `Pregunta ${questionIndex + 1}`;
      heading.append(label, actionButton("remove-question", "Eliminar", questionIndex));
      card.append(heading);

      const text = document.createElement("textarea");
      text.rows = 2;
      text.className = "quiz-editor__question-text";
      text.placeholder = "Escribe la pregunta…";
      text.value = question.text || "";
      text.dataset.quizField = "question";
      text.dataset.questionIndex = String(questionIndex);
      text.setAttribute("aria-label", `Texto de la pregunta ${questionIndex + 1}`);
      card.append(text);

      const choices = document.createElement("div");
      choices.className = "quiz-editor__choices";
      question.choices.forEach(function (_choice, choiceIndex) {
        choices.append(renderChoice(question, questionIndex, choiceIndex));
      });
      const hint = document.createElement("p");
      hint.className = "quiz-editor__hint";
      hint.textContent = "Marca una o varias respuestas correctas.";
      card.append(hint, choices);

      const addChoice = actionButton("add-choice", "Añadir opción", questionIndex);
      addChoice.className = "learn-button";
      card.append(addChoice, renderMedia(question, questionIndex));
      return card;
    }

    function render() {
      builder.replaceChildren();
      if (!state.length) {
        const empty = document.createElement("p");
        empty.className = "quiz-editor__empty";
        empty.textContent = "Añade la primera pregunta para empezar.";
        builder.append(empty);
      }
      state.forEach((question, index) =>
        builder.append(renderQuestion(question, index)),
      );
      sync();
    }

    builder.addEventListener("click", function (event) {
      const control = event.target.closest("[data-quiz-action]");
      if (!control) return;
      const questionIndex = Number(control.dataset.questionIndex);
      const choiceIndex = Number(control.dataset.choiceIndex);
      const question = state[questionIndex];
      if (!question) return;

      if (control.dataset.quizAction === "remove-question") {
        state.splice(questionIndex, 1);
      } else if (control.dataset.quizAction === "add-choice") {
        question.choices.push("");
      } else if (
        control.dataset.quizAction === "remove-choice" &&
        question.choices.length > 2
      ) {
        question.choices.splice(choiceIndex, 1);
        question.correct = question.correct
          .filter((index) => index !== choiceIndex)
          .map((index) => (index > choiceIndex ? index - 1 : index));
        if (!question.correct.length) question.correct = [0];
      }
      render();
      if (control.dataset.quizAction === "add-choice") {
        const last = question.choices.length - 1;
        builder.querySelector(`[data-quiz-field="choice"][data-question-index="${questionIndex}"][data-choice-index="${last}"]`)?.focus();
      } else if (control.dataset.quizAction === "remove-question") {
        const next = Math.min(questionIndex, state.length - 1);
        (builder.querySelector(`[data-quiz-field="question"][data-question-index="${next}"]`) || addQuestionButton).focus();
      } else {
        const next = Math.min(choiceIndex, question.choices.length - 1);
        builder.querySelector(`[data-quiz-field="choice"][data-question-index="${questionIndex}"][data-choice-index="${next}"]`)?.focus();
      }
    });

    builder.addEventListener("input", function (event) {
      const field = event.target.closest("[data-quiz-field]");
      if (!field) return;
      const question = state[Number(field.dataset.questionIndex)];
      if (!question) return;
      if (field.dataset.quizField === "question") question.text = field.value;
      if (field.dataset.quizField === "choice") {
        question.choices[Number(field.dataset.choiceIndex)] = field.value;
      }
      sync();
    });

    builder.addEventListener("change", function (event) {
      const field = event.target.closest("[data-quiz-field]");
      if (!field) return;
      const question = state[Number(field.dataset.questionIndex)];
      if (!question) return;
      if (field.dataset.quizField === "correct") {
        const choiceIndex = Number(field.dataset.choiceIndex);
        if (field.checked && !question.correct.includes(choiceIndex)) {
          question.correct.push(choiceIndex);
        } else if (!field.checked) {
          question.correct = question.correct.filter((index) => index !== choiceIndex);
        }
        sync();
      }
      if (field.dataset.quizField === "media") {
        question[`${field.dataset.mediaField}File`] = field.files[0] || null;
      }
    });

    addQuestionButton.addEventListener("click", function () {
      state.push({ text: "", choices: ["", ""], correct: [0] });
      render();
      builder.querySelector(`[data-quiz-field="question"][data-question-index="${state.length - 1}"]`)?.focus();
    });

    render();
  }

  initialize(document);
  document.addEventListener("quiz-builder:mount", function (event) {
    initialize(event.detail?.root || document);
  });
})();

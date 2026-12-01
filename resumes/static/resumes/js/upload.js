const form = document.querySelector("#analysis-form");
const fileInput = document.querySelector("#resume-file");
const dropZone = document.querySelector("#drop-zone");
const uploadEmpty = document.querySelector("#upload-empty");
const uploadAgain = document.querySelector("#upload-again");
const selectedFileRow = document.querySelector("#selected-file");
const fileName = document.querySelector("#file-name");
const fileSize = document.querySelector("#file-size");
const removeFileButton = document.querySelector("#remove-file");
const uploadFeedback = document.querySelector("#upload-feedback");
const formFeedback = document.querySelector("#form-feedback");
const descriptionInput = document.querySelector("#job-description");
const characterCount = document.querySelector("#character-count");

const maximumFileSize = 10 * 1024 * 1024;
let selectedFile = null;

function readableFileSize(size) {
    if (size < 1024 * 1024) {
        return `${Math.max(1, Math.round(size / 1024))} KB`;
    }
    return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

function showUploadError(message) {
    uploadFeedback.textContent = message;
    uploadFeedback.dataset.state = "error";
}

function clearUploadError() {
    uploadFeedback.textContent = "";
    delete uploadFeedback.dataset.state;
}

function displayFile(file) {
    if (!file) return;

    if (!/\.pdf$/i.test(file.name) || (file.type && file.type !== "application/pdf")) {
        fileInput.value = "";
        showUploadError("Choose a PDF file to continue.");
        return;
    }

    if (file.size > maximumFileSize) {
        fileInput.value = "";
        showUploadError("This file is larger than 10 MB. Choose a smaller PDF.");
        return;
    }

    selectedFile = file;
    fileName.textContent = file.name;
    fileSize.textContent = readableFileSize(file.size);
    selectedFileRow.hidden = false;
    uploadEmpty.hidden = true;
    uploadAgain.hidden = false;
    dropZone.classList.add("is-selected");
    clearUploadError();
    formFeedback.textContent = "";
}

fileInput.addEventListener("change", () => {
    displayFile(fileInput.files[0]);
});

dropZone.addEventListener("dragover", (event) => {
    event.preventDefault();
    dropZone.classList.add("is-dragging");
});

dropZone.addEventListener("dragleave", (event) => {
    if (!dropZone.contains(event.relatedTarget)) {
        dropZone.classList.remove("is-dragging");
    }
});

dropZone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropZone.classList.remove("is-dragging");
    displayFile(event.dataTransfer.files[0]);
});

removeFileButton.addEventListener("click", () => {
    selectedFile = null;
    fileInput.value = "";
    selectedFileRow.hidden = true;
    uploadEmpty.hidden = false;
    uploadAgain.hidden = true;
    dropZone.classList.remove("is-selected");
    clearUploadError();
    formFeedback.textContent = "";
    fileInput.focus();
});

descriptionInput.addEventListener("input", () => {
    const count = descriptionInput.value.length;
    characterCount.textContent = `${count.toLocaleString()} ${count === 1 ? "character" : "characters"}`;
    formFeedback.textContent = "";
});

form.addEventListener("submit", (event) => {
    event.preventDefault();
    clearUploadError();
    formFeedback.dataset.state = "error";

    if (!selectedFile) {
        showUploadError("Add your resume PDF first.");
        fileInput.focus();
        return;
    }

    if (!descriptionInput.value.trim()) {
        formFeedback.textContent = "Add the job description so your next step has context.";
        descriptionInput.focus();
        return;
    }

    formFeedback.dataset.state = "ready";
    formFeedback.textContent = "Analysis is coming soon. Your resume has not been uploaded or saved.";
});

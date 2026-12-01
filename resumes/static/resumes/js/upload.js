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
const skillResults = document.querySelector("#skill-results");
const skillList = document.querySelector("#skill-list");
const submitButton = form.querySelector('button[type="submit"]');
const buttonLabel = submitButton.querySelector(".button-label");

const maximumFileSize = 10 * 1024 * 1024;
let selectedFile = null;
let selectionVersion = 0;

function readableFileSize(size) {
    if (size < 1024 * 1024) {
        return `${Math.max(1, Math.round(size / 1024))} KB`;
    }
    return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

function showUploadError(message) {
    uploadFeedback.textContent = message;
    uploadFeedback.dataset.state = "error";
    dropZone.classList.add("is-invalid");
}

function clearUploadError() {
    uploadFeedback.textContent = "";
    delete uploadFeedback.dataset.state;
    dropZone.classList.remove("is-invalid");
}

function clearSelectedFile() {
    selectionVersion += 1;
    selectedFile = null;
    fileInput.value = "";
    selectedFileRow.hidden = true;
    uploadEmpty.hidden = false;
    uploadAgain.hidden = true;
    dropZone.classList.remove("is-selected", "is-uploaded");
    clearUploadError();
    skillResults.hidden = true;
    skillList.textContent = "";
}

async function hasPdfSignature(file) {
    const header = new TextDecoder().decode(
        await file.slice(0, 1024).arrayBuffer(),
    );
    const trailer = new TextDecoder().decode(
        await file.slice(Math.max(file.size - 1024, 0)).arrayBuffer(),
    );
    return header.includes("%PDF-") && trailer.includes("%%EOF");
}

async function displayFile(file) {
    if (!file) return;

    const currentVersion = ++selectionVersion;
    selectedFile = null;
    selectedFileRow.hidden = true;
    uploadEmpty.hidden = false;
    uploadAgain.hidden = true;
    dropZone.classList.remove("is-selected", "is-uploaded");
    formFeedback.textContent = "";
    delete formFeedback.dataset.state;
    skillResults.hidden = true;
    skillList.textContent = "";
    clearUploadError();

    if (!/\.pdf$/i.test(file.name)) {
        fileInput.value = "";
        showUploadError("Choose a PDF file to continue.");
        return;
    }

    if (file.size > maximumFileSize) {
        fileInput.value = "";
        showUploadError("The PDF must be 10 MB or smaller.");
        return;
    }

    let isPdf;
    try {
        isPdf = await hasPdfSignature(file);
    } catch {
        isPdf = false;
    }

    if (currentVersion !== selectionVersion) return;
    if (!isPdf) {
        fileInput.value = "";
        showUploadError("This file doesn't appear to be a valid PDF. Choose a PDF file.");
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
    const files = event.dataTransfer.files;
    if (!files.length) return;

    fileInput.files = files;
    displayFile(files[0]);
});

removeFileButton.addEventListener("click", () => {
    clearSelectedFile();
    formFeedback.textContent = "";
    delete formFeedback.dataset.state;
    fileInput.focus();
});

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearUploadError();

    if (!selectedFile) {
        showUploadError("Add a valid resume PDF first.");
        fileInput.focus();
        return;
    }

    submitButton.disabled = true;
    submitButton.setAttribute("aria-busy", "true");
    form.setAttribute("aria-busy", "true");
    buttonLabel.textContent = "Uploading…";
    dropZone.classList.add("is-uploading");
    formFeedback.dataset.state = "uploading";
    formFeedback.textContent = "Uploading your resume…";

    try {
        const response = await fetch(form.action || window.location.href, {
            method: "POST",
            body: new FormData(form),
            headers: { "X-Requested-With": "XMLHttpRequest" },
        });
        const result = await response.json();

        if (!response.ok) {
            const message = result.errors?.[0]
                || "We couldn't upload this resume. Check the file and try again.";
            showUploadError(message);
            formFeedback.textContent = "";
            delete formFeedback.dataset.state;
            return;
        }

        formFeedback.dataset.state = result.text_extracted ? "success" : "warning";
        formFeedback.textContent = result.message;
        const skills = Array.isArray(result.skills) ? result.skills : [];
        skillList.textContent = skills.join(", ");
        skillResults.hidden = skills.length === 0;
        dropZone.classList.add("is-uploaded");
    } catch {
        formFeedback.dataset.state = "error";
        formFeedback.textContent = "Upload failed. Check your connection and try again.";
    } finally {
        submitButton.disabled = false;
        submitButton.removeAttribute("aria-busy");
        form.removeAttribute("aria-busy");
        buttonLabel.textContent = "Upload resume";
        dropZone.classList.remove("is-uploading");
    }
});

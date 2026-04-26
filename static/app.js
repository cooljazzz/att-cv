const studentForm = document.getElementById("student-form");
const photoForm = document.getElementById("photo-form");
const classForm = document.getElementById("class-form");
const classSelect = document.getElementById("class-select");
const studentSelect = document.getElementById("student-select");
const toleranceInput = document.getElementById("tolerance-input");
const scheduledStartInput = document.getElementById("scheduled-start-input");
const studentsList = document.getElementById("students-list");
const classesList = document.getElementById("classes-list");
const attendanceList = document.getElementById("attendance-list");
const statusMessage = document.getElementById("status-message");
const refreshClassesButton = document.getElementById("refresh-classes");
const refreshAttendanceButton = document.getElementById("refresh-attendance");

const FRAME_CAPTURE_COUNT = 4;
const FRAME_CAPTURE_DELAY_MS = 250;
const AUTO_SCAN_INTERVAL_MS = 5000;

const cameras = {
  entry: {
    label: "Entry",
    facingMode: "user",
    video: document.getElementById("entry-camera-video"),
    canvas: document.getElementById("entry-capture-canvas"),
    resultBox: document.getElementById("entry-scan-result"),
    startButton: document.getElementById("entry-start-camera"),
    stopButton: document.getElementById("entry-stop-camera"),
    scanButton: document.getElementById("entry-scan-once"),
    startAutoButton: document.getElementById("entry-start-auto-scan"),
    stopAutoButton: document.getElementById("entry-stop-auto-scan"),
    stream: null,
    autoScanTimer: null,
    isScanning: false,
  },
  exit: {
    label: "Exit",
    facingMode: "environment",
    video: document.getElementById("exit-camera-video"),
    canvas: document.getElementById("exit-capture-canvas"),
    resultBox: document.getElementById("exit-scan-result"),
    startButton: document.getElementById("exit-start-camera"),
    stopButton: document.getElementById("exit-stop-camera"),
    scanButton: document.getElementById("exit-scan-once"),
    startAutoButton: document.getElementById("exit-start-auto-scan"),
    stopAutoButton: document.getElementById("exit-stop-auto-scan"),
    stream: null,
    autoScanTimer: null,
    isScanning: false,
  },
};

function setStatus(message) {
  statusMessage.textContent = message;
}

async function request(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const detail = data?.detail ?? "Request failed.";
    if (typeof detail === "string") {
      throw new Error(detail);
    }

    if (detail?.message) {
      const failedFiles = detail.failed_files
        ?.map((item) => `${item.filename}: ${item.error}`)
        .join(" | ");
      throw new Error(
        failedFiles ? `${detail.message} ${failedFiles}` : detail.message,
      );
    }

    throw new Error("Request failed.");
  }

  return data;
}

function renderEmptyState(element, message) {
  element.innerHTML = `<p>${message}</p>`;
}

function normalizeDateString(value) {
  if (!value) {
    return null;
  }

  return /[zZ]|[+-]\d{2}:\d{2}$/.test(value) ? value : `${value}Z`;
}

function formatDateTime(value) {
  const normalized = normalizeDateString(value);
  if (!normalized) {
    return "Not recorded";
  }

  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) {
    return "Invalid time";
  }

  return date.toLocaleString();
}

function formatDateTimeRange(startValue, endValue) {
  return `${formatDateTime(startValue)} to ${formatDateTime(endValue)}`;
}

function formatEntryStatus(status) {
  if (status === "late") {
    return "Late";
  }

  if (status === "on_time") {
    return "On time";
  }

  return "Pending";
}

function formatAttendanceStatus(status) {
  if (status === "completed") {
    return "Completed";
  }

  if (status === "entry_recorded") {
    return "Waiting for exit";
  }

  return "Pending";
}

function toDateTimeLocalValue(date) {
  const offsetMinutes = date.getTimezoneOffset();
  const localDate = new Date(date.getTime() - offsetMinutes * 60000);
  return localDate.toISOString().slice(0, 16);
}

function setDefaultScheduledStart() {
  if (!scheduledStartInput.value) {
    scheduledStartInput.value = toDateTimeLocalValue(new Date());
  }
}

function renderStudents(students) {
  if (!students.length) {
    renderEmptyState(studentsList, "No students added yet.");
    studentSelect.innerHTML = `<option value="">Create a student first</option>`;
    return;
  }

  studentsList.innerHTML = students
    .map(
      (student) => `
        <div class="list-item">
          <strong>${student.name}</strong>
          <span>${student.roll_number}</span>
          <span>${student.photo_count} photo(s)</span>
        </div>
      `,
    )
    .join("");

  const selectedValue = studentSelect.value;
  studentSelect.innerHTML = students
    .map(
      (student) =>
        `<option value="${student.id}">${student.name} (${student.roll_number})</option>`,
    )
    .join("");

  if (students.some((item) => String(item.id) === selectedValue)) {
    studentSelect.value = selectedValue;
  }
}

function renderClasses(classes) {
  if (!classes.length) {
    renderEmptyState(classesList, "No classes created yet.");
    classSelect.innerHTML = `<option value="">Create a class first</option>`;
    return;
  }

  classesList.innerHTML = classes
    .map(
      (classItem) => `
        <div class="list-item">
          <strong>${classItem.title}</strong>
          <span>${classItem.subject || "No subject"}</span>
          <span>${formatDateTimeRange(classItem.scheduled_start, classItem.scheduled_end)}</span>
          <span>Grace: ${classItem.late_buffer_minutes} minute(s)</span>
          <span>${classItem.attendance_count} attendance record(s)</span>
        </div>
      `,
    )
    .join("");

  const selectedValue = classSelect.value;
  classSelect.innerHTML = classes
    .map(
      (classItem) =>
        `<option value="${classItem.id}">${classItem.title} (${formatDateTime(classItem.scheduled_start)})</option>`,
    )
    .join("");

  if (classes.some((item) => String(item.id) === selectedValue)) {
    classSelect.value = selectedValue;
    return;
  }

  classSelect.value = String(classes[0].id);
}

function renderAttendance(records) {
  if (!records.length) {
    renderEmptyState(attendanceList, "No attendance marked yet.");
    return;
  }

  attendanceList.innerHTML = records
    .map(
      (record) => `
        <div class="list-item">
          <strong>${record.student_name}</strong>
          <span>${record.roll_number}</span>
          <span>Entry: ${formatDateTime(record.entry_time)} (${formatEntryStatus(record.entry_status)})</span>
          <span>Exit: ${record.exit_time ? formatDateTime(record.exit_time) : "Pending"}</span>
          <span>Status: ${formatAttendanceStatus(record.attendance_status)}</span>
          <span>Entry confidence: ${(record.entry_confidence * 100).toFixed(1)}%</span>
        </div>
      `,
    )
    .join("");
}

function getScanStatusLabel(item) {
  switch (item.status) {
    case "entry_marked":
      return item.entry_status === "late" ? "Late entry recorded" : "Entry recorded";
    case "entry_already_marked":
      return "Entry already recorded";
    case "exit_marked":
      return "Exit recorded and attendance completed";
    case "exit_already_marked":
      return "Exit already recorded";
    case "exit_too_early":
      return "Exit blocked until class end";
    case "entry_missing":
      return "Entry missing";
    case "liveness_failed":
      return "Live face not confirmed";
    case "unknown":
      return "Unknown live face";
    default:
      return "Scan processed";
  }
}

function renderScanResult(mode, result) {
  const camera = cameras[mode];

  if (!result.results.length) {
    camera.resultBox.innerHTML = `<p>No face detected in the current live scan.</p>`;
    return;
  }

  camera.resultBox.innerHTML = result.results
    .map((item) => {
      const primaryLabel = item.student_name || "Unknown face";
      const secondaryLabel = item.roll_number || "Not enrolled";
      const scheduleLine =
        item.status === "exit_too_early"
          ? `Class ends at ${formatDateTime(item.scheduled_end)}`
          : `Class window: ${formatDateTimeRange(item.scheduled_start, item.scheduled_end)}`;

      return `
        <div class="scan-row">
          <strong>${primaryLabel}</strong>
          <span>${secondaryLabel}</span>
          <span>${getScanStatusLabel(item)}</span>
          <span>${item.message}</span>
          <span>${scheduleLine}</span>
          ${
            item.entry_status
              ? `<span>Entry status: ${formatEntryStatus(item.entry_status)}</span>`
              : ""
          }
          ${
            item.attendance_status
              ? `<span>Attendance: ${formatAttendanceStatus(item.attendance_status)}</span>`
              : ""
          }
          ${
            item.confidence
              ? `<span>Confidence: ${(item.confidence * 100).toFixed(1)}%</span>`
              : ""
          }
        </div>
      `;
    })
    .join("");
}

async function loadStudents() {
  const data = await request("/api/students");
  renderStudents(data.students);
}

async function loadClasses() {
  const data = await request("/api/classes");
  renderClasses(data.classes);
}

async function loadAttendance() {
  const classId = classSelect.value;
  if (!classId) {
    renderEmptyState(attendanceList, "Select or create a class first.");
    return;
  }

  const data = await request(`/api/attendance/${classId}`);
  renderAttendance(data.attendance);
}

async function createStudentWithPhotos(formElement) {
  const formData = new FormData();
  const name = formElement.elements.name.value.trim();
  const rollNumber = formElement.elements.roll_number.value.trim();
  const files = formElement.elements.photos.files;

  formData.append("name", name);
  formData.append("roll_number", rollNumber);

  const student = await request("/api/students", {
    method: "POST",
    body: formData,
  });

  const photoData = new FormData();
  for (const file of files) {
    photoData.append("files", file);
  }

  const uploadResult = await request(`/api/students/${student.id}/photos`, {
    method: "POST",
    body: photoData,
  });

  const failedFiles = uploadResult.failed_uploads?.length
    ? ` Failed: ${uploadResult.failed_uploads
        .map((item) => `${item.filename} (${item.error})`)
        .join(", ")}`
    : "";

  setStatus(
    `Student saved and ${uploadResult.successful_uploads.length} photo(s) enrolled.${failedFiles}`,
  );
}

async function createClass(formElement) {
  const formData = new FormData();
  const scheduledStart = formElement.elements.scheduled_start.value;

  formData.append("title", formElement.elements.title.value.trim());
  formData.append("subject", formElement.elements.subject.value.trim());
  formData.append("scheduled_start", new Date(scheduledStart).toISOString());
  formData.append(
    "duration_minutes",
    formElement.elements.duration_minutes.value.trim(),
  );
  formData.append(
    "late_buffer_minutes",
    formElement.elements.late_buffer_minutes.value.trim(),
  );

  const result = await request("/api/classes", {
    method: "POST",
    body: formData,
  });

  setStatus(
    `Class created: ${result.title}. ${formatDateTimeRange(result.scheduled_start, result.scheduled_end)}.`,
  );

  return result;
}

async function uploadMorePhotos() {
  const studentId = studentSelect.value;
  if (!studentId) {
    throw new Error("Select a student first.");
  }

  const files = photoForm.elements.photos.files;
  if (!files.length) {
    throw new Error("Choose at least one photo.");
  }

  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }

  const result = await request(`/api/students/${studentId}/photos`, {
    method: "POST",
    body: formData,
  });

  const failedFiles = result.failed_uploads?.length
    ? ` Failed: ${result.failed_uploads
        .map((item) => `${item.filename} (${item.error})`)
        .join(", ")}`
    : "";

  setStatus(
    `Uploaded ${result.successful_uploads.length} more photo(s).${failedFiles}`,
  );
}

function wait(milliseconds) {
  return new Promise((resolve) => {
    window.setTimeout(resolve, milliseconds);
  });
}

async function startCamera(mode) {
  const camera = cameras[mode];
  if (camera.stream) {
    return;
  }

  try {
    camera.stream = await navigator.mediaDevices.getUserMedia({
      video: {
        width: { ideal: 1280 },
        height: { ideal: 720 },
        facingMode: { ideal: camera.facingMode },
      },
      audio: false,
    });
    camera.video.srcObject = camera.stream;
    setStatus(`${camera.label} camera started.`);
  } catch (primaryError) {
    camera.stream = await navigator.mediaDevices.getUserMedia({
      video: true,
      audio: false,
    });
    camera.video.srcObject = camera.stream;
    setStatus(
      `${camera.label} camera started with the default webcam because the preferred camera was unavailable.`,
    );
  }
}

function stopAutoScan(mode, silent = false) {
  const camera = cameras[mode];
  if (!camera.autoScanTimer) {
    return;
  }

  window.clearInterval(camera.autoScanTimer);
  camera.autoScanTimer = null;

  if (!silent) {
    setStatus(`${camera.label} auto scan stopped.`);
  }
}

function stopCamera(mode) {
  const camera = cameras[mode];
  if (!camera.stream) {
    return;
  }

  camera.stream.getTracks().forEach((track) => track.stop());
  camera.stream = null;
  camera.video.srcObject = null;
  stopAutoScan(mode, true);
  setStatus(`${camera.label} camera stopped.`);
}

async function captureFrameSequence(mode) {
  const camera = cameras[mode];

  if (!camera.stream) {
    throw new Error(`Start the ${camera.label.toLowerCase()} camera first.`);
  }

  if (!camera.video.videoWidth || !camera.video.videoHeight) {
    throw new Error("Wait a moment for the camera preview to start.");
  }

  camera.canvas.width = camera.video.videoWidth;
  camera.canvas.height = camera.video.videoHeight;
  const context = camera.canvas.getContext("2d");
  const frames = [];

  for (let index = 0; index < FRAME_CAPTURE_COUNT; index += 1) {
    context.drawImage(camera.video, 0, 0, camera.canvas.width, camera.canvas.height);

    const blob = await new Promise((resolve) =>
      camera.canvas.toBlob(resolve, "image/jpeg", 0.92),
    );

    if (!blob) {
      throw new Error("Could not capture the current live frame.");
    }

    frames.push(blob);

    if (index < FRAME_CAPTURE_COUNT - 1) {
      await wait(FRAME_CAPTURE_DELAY_MS);
    }
  }

  return frames;
}

async function runScan(mode) {
  const camera = cameras[mode];
  if (camera.isScanning) {
    return;
  }

  const classId = classSelect.value;
  if (!classId) {
    throw new Error("Select a class before scanning.");
  }

  camera.isScanning = true;
  setStatus(
    `${camera.label} scan started. Ask the student to blink or turn slightly during capture.`,
  );

  try {
    const frames = await captureFrameSequence(mode);
    const formData = new FormData();
    frames.forEach((frame, index) => {
      formData.append("frames", frame, `${mode}-${index}.jpg`);
    });
    formData.append("mode", mode);
    formData.append("tolerance", toleranceInput.value);

    const result = await request(`/api/attendance/scan/${classId}`, {
      method: "POST",
      body: formData,
    });

    renderScanResult(mode, result);

    const primaryResult = result.results[0];
    setStatus(
      primaryResult?.message ||
        `${camera.label} scan complete. Frames with face: ${result.frames_with_face}.`,
    );

    await loadAttendance();
    await loadClasses();
  } finally {
    camera.isScanning = false;
  }
}

function startAutoScan(mode) {
  const camera = cameras[mode];
  if (camera.autoScanTimer) {
    return;
  }

  camera.autoScanTimer = window.setInterval(async () => {
    if (camera.isScanning) {
      return;
    }

    try {
      await runScan(mode);
    } catch (error) {
      setStatus(error.message);
      stopAutoScan(mode, true);
    }
  }, AUTO_SCAN_INTERVAL_MS);

  setStatus(
    `${camera.label} auto scan started. A ${FRAME_CAPTURE_COUNT}-frame live scan will run every ${AUTO_SCAN_INTERVAL_MS / 1000} seconds.`,
  );
}

studentForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await createStudentWithPhotos(studentForm);
    studentForm.reset();
    await loadStudents();
  } catch (error) {
    setStatus(error.message);
  }
});

photoForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await uploadMorePhotos();
    photoForm.reset();
    await loadStudents();
  } catch (error) {
    setStatus(error.message);
  }
});

classForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const createdClass = await createClass(classForm);
    classForm.reset();
    setDefaultScheduledStart();
    await loadClasses();
    classSelect.value = String(createdClass.id);
    await loadAttendance();
  } catch (error) {
    setStatus(error.message);
  }
});

classSelect.addEventListener("change", async () => {
  try {
    await loadAttendance();
  } catch (error) {
    setStatus(error.message);
  }
});

Object.entries(cameras).forEach(([mode, camera]) => {
  camera.startButton.addEventListener("click", async () => {
    try {
      await startCamera(mode);
    } catch (error) {
      setStatus(error.message);
    }
  });

  camera.stopButton.addEventListener("click", () => {
    stopCamera(mode);
  });

  camera.scanButton.addEventListener("click", async () => {
    try {
      await startCamera(mode);
      await runScan(mode);
    } catch (error) {
      setStatus(error.message);
    }
  });

  camera.startAutoButton.addEventListener("click", async () => {
    try {
      await startCamera(mode);
      startAutoScan(mode);
    } catch (error) {
      setStatus(error.message);
    }
  });

  camera.stopAutoButton.addEventListener("click", () => {
    stopAutoScan(mode);
  });
});

refreshClassesButton.addEventListener("click", async () => {
  try {
    await loadClasses();
  } catch (error) {
    setStatus(error.message);
  }
});

refreshAttendanceButton.addEventListener("click", async () => {
  try {
    await loadAttendance();
  } catch (error) {
    setStatus(error.message);
  }
});

window.addEventListener("beforeunload", () => {
  Object.keys(cameras).forEach((mode) => {
    stopCamera(mode);
  });
});

async function init() {
  setDefaultScheduledStart();

  try {
    const health = await request("/api/health");
    setStatus(
      `Ready. Students: ${health.students}, classes: ${health.classes}, attendance records: ${health.attendance_records}.`,
    );
    await loadStudents();
    await loadClasses();
    await loadAttendance();
  } catch (error) {
    setStatus(error.message);
  }
}

init();

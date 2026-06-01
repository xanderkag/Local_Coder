const expressionEl = document.querySelector("#expression");
const resultEl = document.querySelector("#result");
const keypad = document.querySelector(".keypad");

const state = {
  left: null,
  operator: null,
  current: "0",
  shouldResetCurrent: false,
};

const operators = {
  "+": (a, b) => a + b,
  "-": (a, b) => a - b,
  "*": (a, b) => a * b,
  "/": (a, b) => {
    if (b === 0) throw new Error("Division by zero");
    return a / b;
  },
};

const operatorLabels = {
  "+": "+",
  "-": "−",
  "*": "×",
  "/": "÷",
};

function inputNumber(value) {
  clearError();
  if (state.shouldResetCurrent || state.current === "0") {
    state.current = value;
    state.shouldResetCurrent = false;
  } else if (state.current.length < 14) {
    state.current += value;
  }
  render();
}

function inputDecimal() {
  clearError();
  if (state.shouldResetCurrent) {
    state.current = "0";
    state.shouldResetCurrent = false;
  }
  if (!state.current.includes(".")) {
    state.current += ".";
  }
  render();
}

function chooseOperator(operator) {
  clearError();
  const currentValue = Number(state.current);

  if (state.operator && !state.shouldResetCurrent) {
    calculate();
  } else {
    state.left = currentValue;
  }

  state.operator = operator;
  state.shouldResetCurrent = true;
  render();
}

function calculate() {
  if (!state.operator || state.left === null) return;

  try {
    const right = Number(state.current);
    const value = operators[state.operator](state.left, right);
    state.current = formatNumber(value);
    state.left = value;
    state.operator = null;
    state.shouldResetCurrent = true;
  } catch (error) {
    state.current = "Error";
    state.left = null;
    state.operator = null;
    state.shouldResetCurrent = true;
    resultEl.classList.add("error");
  }

  render();
}

function clearCalculator() {
  state.left = null;
  state.operator = null;
  state.current = "0";
  state.shouldResetCurrent = false;
  clearError();
  render();
}

function backspace() {
  clearError();
  if (state.shouldResetCurrent || state.current.length === 1) {
    state.current = "0";
    state.shouldResetCurrent = false;
  } else {
    state.current = state.current.slice(0, -1);
  }
  render();
}

function percent() {
  clearError();
  state.current = formatNumber(Number(state.current) / 100);
  render();
}

function formatNumber(value) {
  if (!Number.isFinite(value)) return "Error";
  const rounded = Number.parseFloat(value.toPrecision(12));
  return String(rounded);
}

function clearError() {
  if (state.current === "Error") {
    state.current = "0";
  }
  resultEl.classList.remove("error");
}

function render() {
  if (state.operator && state.left !== null) {
    expressionEl.textContent = `${formatNumber(state.left)} ${operatorLabels[state.operator]}`;
  } else {
    expressionEl.textContent = "0";
  }
  resultEl.textContent = state.current;
}

keypad.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;

  if (button.dataset.number) {
    inputNumber(button.dataset.number);
    return;
  }

  if (button.dataset.operator) {
    chooseOperator(button.dataset.operator);
    return;
  }

  const actions = {
    clear: clearCalculator,
    backspace,
    percent,
    decimal: inputDecimal,
    equals: calculate,
  };
  actions[button.dataset.action]?.();
});

document.addEventListener("keydown", (event) => {
  if (/^\d$/.test(event.key)) inputNumber(event.key);
  if (event.key === ".") inputDecimal();
  if (["+", "-", "*", "/"].includes(event.key)) chooseOperator(event.key);
  if (event.key === "Enter" || event.key === "=") calculate();
  if (event.key === "Backspace") backspace();
  if (event.key === "Escape") clearCalculator();
  if (event.key === "%") percent();
});

render();

import React, { useLayoutEffect, useRef } from "react"
import TomSelect from "tom-select/base"
import dropdownInput from "tom-select/plugins/dropdown_input/plugin.js"
import "tom-select/dist/css/tom-select.css"
import "./search-select.css"

TomSelect.define("dropdown_input", dropdownInput)

export function exerciseOptions(exercises) {
  return Object.entries(exercises).map(([id, ex]) => [id, ex.name, ex.group + " · " + ex.view])
}

// Keep searches inside the current dialog, including on small screens.
function placeMenu() {
  const bounds = this.wrapper.getBoundingClientRect()
  const panel = this.wrapper.closest(".chat-intake, dialog")?.getBoundingClientRect()
  const below = Math.min(window.innerHeight, panel?.bottom ?? Infinity) - bounds.bottom
  const above = bounds.top - Math.max(0, panel?.top ?? 0)
  const up = below < 255 && above > below
  this.wrapper.classList.toggle("opens-up", up)
  this.dropdown_content.style.maxHeight = Math.max(90, Math.min(260, (up ? above : below) - 78)) + "px"
}

export function SearchSelect({
  label,
  hideLabel = false,
  options,
  value,
  defaultValue,
  onChange,
  disabled = false,
  name,
  id,
  className = "",
}) {
  const native = useRef(null)
  // The catalog is rebuilt on camera frames and polling. Only rebuild the
  // widget when the choices actually change, so an active search survives.
  const signature = JSON.stringify(options)
  useLayoutEffect(() => {
    const node = native.current
    // Tom Select reorders option nodes. Let it own them and keep the native
    // select for form submission and change events.
    node.replaceChildren(
      ...options.map(([key, text, detail]) => {
        const option = new Option(text, key)
        if (detail) option.dataset.detail = detail
        return option
      }),
    )
    node.value = value ?? defaultValue ?? options[0]?.[0] ?? ""
    const picker = new TomSelect(node, {
      plugins: ["dropdown_input"],
      allowEmptyOption: true,
      onDelete: () => false,
      closeAfterSelect: true,
      maxOptions: null,
      refreshThrottle: 0,
      searchField: ["text", "detail"],
      placeholder: "Search…",
      onDropdownOpen: placeMenu,
      render: {
        option(data, escape) {
          return (
            "<div>" +
            escape(data.text) +
            (data.detail ? "<small>" + escape(data.detail) + "</small>" : "") +
            "</div>"
          )
        },
        no_results: () => '<div class="no-results">No matches found</div>',
      },
    })
    picker.control.setAttribute("aria-label", label)
    picker.control_input.setAttribute("aria-label", "Search " + label)
    picker.control_input.setAttribute("role", "searchbox")
    picker.control_input.setAttribute("aria-controls", picker.dropdown_content.id)
    return () => picker.destroy()
  }, [signature, label, id, defaultValue])

  useLayoutEffect(() => {
    const picker = native.current.tomselect
    if (value !== undefined && picker.getValue() !== String(value))
      picker.setValue([String(value)], true)
    if (picker.isDisabled !== disabled) disabled ? picker.disable() : picker.enable()
    picker.control.setAttribute("aria-disabled", String(disabled))
  }, [value, disabled, signature, label, id, defaultValue])

  return (
    <div className={"search-field " + className}>
      {!hideLabel && <span>{label}</span>}
      <select
        ref={native}
        name={name}
        id={id}
        hidden
        disabled={disabled}
        onChange={(e) => onChange?.(e.target.value)}
      />
    </div>
  )
}

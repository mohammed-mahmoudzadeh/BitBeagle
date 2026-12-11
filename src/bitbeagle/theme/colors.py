"""Color tokens — flat, professional, WCAG AA compliant."""
from __future__ import annotations

import flet as ft


def build_palette(dark: bool) -> dict:
    """Semantic palette -- monochrome, layered (bg < surface < surface_2 < surface_3).

    Dark mode is an off-black ramp so cards read as raised panels instead of
    outlined boxes on a void; light mode is a soft grey canvas with white cards.
    """
    if dark:
        return {
            # Surfaces (each step is one layer higher)
            "bg":             "#09090b",
            "bg_top":         "#14141a",   # soft glow at the top of the window
            "bg_bottom":      "#08080a",
            "surface":        "#131317",
            "surface_2":      "#1b1b20",
            "surface_3":      "#222226",
            "surface_hover":  "#1c1c20",
            # Borders
            "border":         "#2a2a31",
            "border_soft":    "#1c1c20",
            "border_strong":  "#3a3a41",
            # Text
            "text":           "#f4f4f5",
            "text_dim":       "#d4d4d8",
            "text_muted":     "#a1a1aa",
            "text_faint":     "#71717a",
            # Accent (monochrome: white in dark mode)
            "primary":        "#fafafa",
            "primary_hover":  "#e4e4e7",
            "primary_bg":     "#222226",
            "on_primary":     "#09090b",
            # Status
            "success":        "#4ade80",
            "success_bg":     "#0f2a1a",
            "error":          "#f87171",
            "error_bg":       "#2a1010",
            "warning":        "#fbbf24",
            "warning_bg":     "#2a2008",
            "info":           "#60a5fa",
            "info_bg":        "#0c2236",
            "status_online":  "#22c55e",
            "status_offline": "#71717a",
            # Misc
            "shadow":         "#000000",
        }
    return {
        "bg":             "#f4f5f8",
        "bg_top":         "#ffffff",
        "bg_bottom":      "#eef0f5",
        "surface":        "#ffffff",
        "surface_2":      "#f4f4f6",
        "surface_3":      "#e8e8ec",
        "surface_hover":  "#f0f0f3",
        "border":         "#e1e3ea",
        "border_soft":    "#eeeef2",
        "border_strong":  "#d2d2d9",
        "text":           "#18181b",
        "text_dim":       "#3f3f46",
        "text_muted":     "#5b5b66",
        "text_faint":     "#a1a1aa",
        # Accent (monochrome: near-black in light mode)
        "primary":        "#18181b",
        "primary_hover":  "#3f3f46",
        "primary_bg":     "#ececf0",
        "on_primary":     "#ffffff",
        "success":        "#15803d",
        "success_bg":     "#ecfdf3",
        "error":          "#dc2626",
        "error_bg":       "#fef2f2",
        "warning":        "#b45309",
        "warning_bg":     "#fffbeb",
        "info":           "#0369a1",
        "info_bg":        "#f0f9ff",
        "status_online":  "#16a34a",
        "status_offline": "#a1a1aa",
        "shadow":         "#000000",
    }


def card_shadow(dark: bool):
    """Soft lift for cards on the light canvas; dark mode relies on layering."""
    if dark:
        return None
    return [
        ft.BoxShadow(
            blur_radius=18, spread_radius=0,
            color=ft.Colors.with_opacity(0.07, "#1b2440"),
            offset=ft.Offset(0, 4),
        ),
        ft.BoxShadow(
            blur_radius=2, spread_radius=0,
            color=ft.Colors.with_opacity(0.04, "#000000"),
            offset=ft.Offset(0, 1),
        ),
    ]
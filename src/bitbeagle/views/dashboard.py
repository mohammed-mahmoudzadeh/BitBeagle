"""Dashboard — polished, monochrome."""
from __future__ import annotations

import asyncio
import flet as ft
import os

from ..config import IS_ANDROID
from ..core.fileinfo import scan_folder
from ..core.share.android_services import (
    is_ignoring_battery_optimizations,
    has_storage_permission,
)
from ..theme import Space, Radius, Type, BP
from ..components import (
    SecondaryButton, SectionCard, LabeledField, TextInput,
    StatusChip, IconActionButton, vspace,
)
from ..components.action_button import ActionButton
from ._scaffold import page_scaffold


def _format_android_path(path: str) -> tuple[str, str]:
    if not path:
        return "No folder selected", ""
    path = path.rstrip("/")
    if path == "/storage/emulated/0":
        return "Internal Storage", "Root of internal storage"
    if path.startswith("/storage/emulated/0/"):
        short_path = path.replace("/storage/emulated/0/", "~/")
        return os.path.basename(path) or path, short_path
    return os.path.basename(path) or path, path


# ============================================================
# Copy button (spinner → checkmark → revert)
# ============================================================
def _copy_url_button(P, handlers, size):
    is_done = {"value": False}
    is_loading = {"value": False}
    state_ref = {
        "icon": ft.Icon(ft.Icons.CONTENT_COPY_ROUNDED, size=22, color=P["text_dim"]),
        "spinner": ft.ProgressRing(width=18, height=18, stroke_width=2,
                                   color=P["text_dim"], visible=False),
    }
    content = ft.Stack([state_ref["icon"], state_ref["spinner"]], width=22, height=22)
    btn = ft.Container(
        content=content,
        width=size, height=size,
        border_radius=Radius.md,
        alignment=ft.Alignment.CENTER,
        ink=True,
        tooltip="Copy URL",
        animate=ft.Animation(150, ft.AnimationCurve.EASE_OUT),
    )

    def _set_icon(name, color):
        new_icon = ft.Icon(name, size=22, color=color)
        state_ref["icon"] = new_icon
        content.controls = [new_icon, state_ref["spinner"]]
        try: btn.update()
        except Exception: pass

    async def _do_copy():
        is_loading["value"] = True
        state_ref["icon"].visible = False
        state_ref["spinner"].visible = True
        try: btn.update()
        except Exception: pass

        await asyncio.sleep(0.2)
        try:
            await ft.Clipboard().set(handlers["_get_url"]())
        except Exception:
            pass

        state_ref["spinner"].visible = False
        is_loading["value"] = False
        _set_icon(ft.Icons.CHECK_ROUNDED, P["text"])

        await asyncio.sleep(1.5)
        _set_icon(ft.Icons.CONTENT_COPY_ROUNDED, P["text_dim"])
        is_done["value"] = False

    def _on_click(e):
        if is_loading["value"] or is_done["value"]:
            return
        is_done["value"] = True
        try:
            e.page.run_task(_do_copy)
        except Exception:
            is_done["value"] = False

    btn.on_click = _on_click

    def _on_hover(e):
        try:
            btn.bgcolor = P["surface_2"] if e.data == "true" else "transparent"
            btn.update()
        except Exception: pass
    btn.on_hover = _on_hover
    return btn


# ============================================================
# Open button (spinner only, until the browser opens)
# ============================================================
def _open_url_button(P, handlers, size):
    is_loading = {"value": False}
    state_ref = {
        "icon": ft.Icon(ft.Icons.OPEN_IN_NEW_ROUNDED, size=22, color=P["text_dim"]),
        "spinner": ft.ProgressRing(width=18, height=18, stroke_width=2,
                                   color=P["text_dim"], visible=False),
    }
    content = ft.Stack([state_ref["icon"], state_ref["spinner"]], width=22, height=22)
    btn = ft.Container(
        content=content,
        width=size, height=size,
        border_radius=Radius.md,
        alignment=ft.Alignment.CENTER,
        ink=True,
        tooltip="Open in browser",
        animate=ft.Animation(150, ft.AnimationCurve.EASE_OUT),
    )

    async def _do_open():
        is_loading["value"] = True
        state_ref["icon"].visible = False
        state_ref["spinner"].visible = True
        try: btn.update()
        except Exception: pass

        try:
            await ft.UrlLauncher().launch_url(handlers["_get_url"]())
        except Exception:
            try:
                import webbrowser
                webbrowser.open(handlers["_get_url"]())
            except Exception:
                pass

        await asyncio.sleep(0.4)
        state_ref["spinner"].visible = False
        state_ref["icon"].visible = True
        is_loading["value"] = False
        try: btn.update()
        except Exception: pass

    def _on_click(e):
        if is_loading["value"]:
            return
        try:
            e.page.run_task(_do_open)
        except Exception:
            is_loading["value"] = False

    btn.on_click = _on_click

    def _on_hover(e):
        try:
            btn.bgcolor = P["surface_2"] if e.data == "true" else "transparent"
            btn.update()
        except Exception: pass
    btn.on_hover = _on_hover
    return btn


def build_dashboard(P, state, handlers, page_width=1200):
    toggle_server = handlers["toggle_server"]
    is_narrow = page_width < BP.md

    # ============================================================
    # Warning Banners
    # ============================================================
    banners = []
    if IS_ANDROID:
        if not has_storage_permission():
            banners.append(ft.Container(
                content=ft.Row([
                    ft.Icon(ft.Icons.FOLDER_OFF_ROUNDED, color=P["warning"], size=20),
                    ft.Container(width=Space.sm),
                    ft.Text("Storage permission not granted. Tap 'Fix' to allow file access.",
                            color=P["warning"], size=12, expand=True),
                    ft.TextButton("Fix", on_click=lambda e: handlers["request_permissions"](),
                                  style=ft.ButtonStyle(color=P["warning"])),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.Padding.all(Space.md), bgcolor=P["warning_bg"],
                border=ft.Border.all(1, P["warning"]), border_radius=Radius.md,
            ))
            banners.append(ft.Container(height=Space.sm))

        if not is_ignoring_battery_optimizations():
            banners.append(ft.Container(
                content=ft.Row([
                    ft.Icon(ft.Icons.BATTERY_ALERT_ROUNDED, color=P["warning"], size=20),
                    ft.Container(width=Space.sm),
                    ft.Text("Background server may stop. Tap 'Fix' to allow background usage.",
                            color=P["warning"], size=12, expand=True),
                    ft.TextButton("Fix", on_click=lambda e: handlers["request_battery_exemption"](),
                                  style=ft.ButtonStyle(color=P["warning"])),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.Padding.all(Space.md), bgcolor=P["warning_bg"],
                border=ft.Border.all(1, P["warning"]), border_radius=Radius.md,
            ))
            banners.append(ft.Container(height=Space.md))

    # ============================================================
    # Hero — access URL
    # ============================================================
    link_icon_size = 30 if is_narrow else 34
    url_text_size = 17 if is_narrow else 20
    url_gap = Space.md

    link_icon = ft.Container(
        content=ft.Icon(ft.Icons.LINK_ROUNDED, size=link_icon_size, color=P["text_dim"]),
        padding=ft.Padding.only(top=2),
    )

    url_row = ft.Row(
        [
            link_icon,
            ft.Container(width=url_gap),
            ft.Text(state.access_url, color=P["text"], size=url_text_size,
                    weight=ft.FontWeight.W_500, selectable=True, max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS, expand=True),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=0, tight=True,
    )

    if is_narrow:
        hero_content = ft.Column(
            [
                ft.Row(
                    [
                        ft.Text("Access URL", color=P["text"], size=15, weight=ft.FontWeight.W_600),
                        ft.Container(expand=True),
                        _copy_url_button(P, handlers, 32),
                        ft.Container(width=Space.sm),
                        _open_url_button(P, handlers, 32),
                        ft.Container(width=Space.sm),
                        IconActionButton(P, icon=ft.Icons.QR_CODE_ROUNDED, on_click=lambda e: handlers["show_qr"](), tooltip="Show QR code", size=32),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Container(height=Space.md),
                ft.Container(content=url_row, padding=0, bgcolor=ft.Colors.TRANSPARENT),
            ],
            spacing=0, tight=True,
        )
    else:
        hero_content = ft.Row(
            [
                ft.Container(content=url_row, padding=0, bgcolor=ft.Colors.TRANSPARENT, expand=True),
                _copy_url_button(P, handlers, 36),
                ft.Container(width=Space.sm),
                _open_url_button(P, handlers, 36),
                ft.Container(width=Space.sm),
                IconActionButton(P, icon=ft.Icons.QR_CODE_ROUNDED, on_click=lambda e: handlers["show_qr"](), tooltip="Show QR code", size=36),
                ft.Container(width=Space.md),
                StatusChip(P, "Online" if state.server_running else "Offline",
                           "online" if state.server_running else "offline"),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    hero = SectionCard(P, dark=state.dark, padding=Space.lg, content=hero_content)

    # ============================================================
    # Server card
    # ============================================================

    # --- PORT FIELD ---
    if state.server_running:
        port_field = ft.Container(
            content=ft.Text(state.port, color=P["text_muted"], size=15),
            height=46,
            bgcolor=P["bg"],
            border=ft.Border.all(1, P["border"]),
            border_radius=Radius.lg,
            padding=ft.Padding.symmetric(horizontal=Space.md, vertical=0),
            alignment=ft.Alignment.CENTER_LEFT,
        )
    else:
        port_field = TextInput(
            P, hint="8000", value=state.port,
            on_change=lambda e: handlers["set_port"](e.control.value),
        )

    # --- INTERFACE FIELD (Custom Modern Dropdown) ---
    iface_options = [
        ft.PopupMenuItem(
            content=ft.Container(
                content=ft.Text(f"{label} · {ip}", size=14, color=P["text"]),
                padding=ft.Padding.symmetric(horizontal=Space.sm, vertical=Space.xs),
            ),
            on_click=lambda e, idx=i: handlers["on_iface_change"](idx)
        )
        for i, (label, ip) in enumerate(state.interfaces)
    ] or [
        ft.PopupMenuItem(
            content=ft.Container(
                content=ft.Text("All Interfaces · 0.0.0.0", size=14, color=P["text"]),
                padding=ft.Padding.symmetric(horizontal=Space.sm, vertical=Space.xs),
            )
        )
    ]

    current_label = "All Interfaces · 0.0.0.0"
    if 0 <= state.iface_index < len(state.interfaces):
        label, ip = state.interfaces[state.iface_index]
        current_label = f"{label} · {ip}"

    iface_content = ft.Row(
        [
            ft.Text(
                current_label,
                color=P["text"] if not state.server_running else P["text_muted"],
                size=15,
                expand=True,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
            ft.Icon(
                ft.Icons.TUNE_ROUNDED if not state.server_running else ft.Icons.LOCK_OUTLINE_ROUNDED,
                size=18,
                color=P["text_muted"]
            )
        ],
        spacing=0,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    iface_control_base = ft.Container(
        content=iface_content,
        height=46,
        bgcolor=P["bg"],
        border=ft.Border.all(1, P["border"]),
        border_radius=Radius.lg,
        padding=ft.Padding.symmetric(horizontal=Space.md, vertical=0),
        alignment=ft.Alignment.CENTER_LEFT,
        animate=ft.Animation(200, ft.AnimationCurve.EASE_OUT),
    )

    if not state.server_running:
        # NOTE: Flet 1.0.4 does not support menu_style or menu_padding in PopupMenuButton.
        # We apply background color, shape, and elevation directly.
        iface_control = ft.PopupMenuButton(
            content=iface_control_base,
            items=iface_options,
            tooltip="Select Network Interface",
            bgcolor=P["surface"],
            elevation=4,
            shape=ft.RoundedRectangleBorder(radius=Radius.lg),
        )
        def _on_hover(e):
            try:
                iface_control_base.border = ft.Border.all(1, P["border_strong"] if e.data == "true" else P["border"])
                iface_control_base.update()
            except Exception: pass
        iface_control.on_hover = _on_hover
    else:
        iface_control = iface_control_base

    if is_narrow:
        port_iface_block = ft.Column(
            [
                LabeledField(P, "Port", port_field),
                ft.Container(height=Space.md),
                LabeledField(P, "Interface", iface_control),
            ],
            spacing=0,
            tight=True,
        )
    else:
        port_iface_block = ft.Row(
            [
                ft.Container(
                    content=LabeledField(P, "Port", port_field),
                    width=120,
                ),
                ft.Container(width=Space.md),
                ft.Container(
                    content=LabeledField(P, "Interface", iface_control),
                    expand=True,
                ),
            ],
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )

    server_content = ft.Column(
        [
            port_iface_block,
            vspace(Space.lg),
            ft.Row(
                [
                    ft.Container(
                        content=(
                            ActionButton(P, "Stop Server", icon=ft.Icons.POWER_SETTINGS_NEW_ROUNDED,
                                         on_click=toggle_server, kind="destructive")
                            if state.server_running else
                            ActionButton(P, "Start Server", icon=ft.Icons.POWER_SETTINGS_NEW_ROUNDED,
                                         on_click=toggle_server, kind="primary")
                        ),
                        expand=True,
                    ),
                    ft.Container(width=Space.sm),
                    ft.Container(
                        content=ActionButton(P, "Refresh IP", icon=ft.Icons.SYNC_ROUNDED,
                                             on_click=handlers["refresh_ip"], kind="secondary",
                                             disabled=state.server_running),
                        expand=True,
                    ),
                ],
                spacing=0, wrap=False,
            ),
        ],
        spacing=0, tight=True,
    )

    server_card = SectionCard(
        P, dark=state.dark, title="Server",
        subtitle="Choose interface and port, then start.",
        padding=ft.Padding.symmetric(horizontal=Space.lg, vertical=Space.lg),
        content=server_content,
    )

    # ============================================================
    # Shared folder card
    # ============================================================
    folder_buttons = ft.Row(
        [
            ft.Container(
                content=ActionButton(P, "Pick folder", icon=ft.Icons.FOLDER_OPEN_ROUNDED,
                                     on_click=handlers["pick_folder"], kind="secondary"),
                expand=True,
            ),
            ft.Container(width=Space.sm),
            ft.Container(
                content=ActionButton(P, "Share all", icon=ft.Icons.PUBLIC_ROUNDED,
                                     on_click=handlers["share_all"], kind="secondary"),
                expand=True,
            ),
        ],
        spacing=0, wrap=False,
    )

    if state.share_dir:
        try:
            info = scan_folder(state.share_dir)
            folder_summary = info.summary_hidden_count
        except Exception:
            folder_summary = "Unable to read folder"

        folder_name, folder_path = _format_android_path(state.share_dir)

        if IS_ANDROID and folder_name == "Internal Storage":
            folder_icon = ft.Icons.PHONE_ANDROID_ROUNDED
        elif not IS_ANDROID and state.share_dir == str(os.path.expanduser("~")):
            folder_icon = ft.Icons.COMPUTER_ROUNDED
        else:
            folder_icon = ft.Icons.FOLDER_ROUNDED

        folder_info = ft.Container(
            content=ft.Row(
                [
                    ft.Container(content=ft.Icon(folder_icon, size=24, color=P["text"]),
                                 width=44, height=44, alignment=ft.Alignment.CENTER),
                    ft.Container(width=Space.md),
                    ft.Column([
                        ft.Text(folder_name, color=P["text"], size=14,
                                weight=ft.FontWeight.W_600, max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS),
                        ft.Text(f"{folder_path}  ·  {folder_summary}" if folder_path else folder_summary,
                                color=P["text_muted"], size=11, weight=ft.FontWeight.W_400,
                                max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    ], spacing=2, tight=True, expand=True),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=0, vertical=Space.sm),
            bgcolor=ft.Colors.TRANSPARENT,
        )

        divider = ft.Container(height=1, bgcolor=P["border"],
                               margin=ft.Margin.only(top=Space.md, bottom=Space.sm))

        folder_content = ft.Column(
            [folder_buttons, divider, ft.Container(expand=True), folder_info, ft.Container(expand=True)],
            spacing=0, tight=True, expand=True,
        )
    else:
        placeholder_icon = ft.Container(
            content=ft.Icon(ft.Icons.FOLDER_OPEN_ROUNDED, size=24, color=P["text_muted"]),
            width=44, height=44, border_radius=Radius.md,
            bgcolor=P["surface_2"], border=ft.Border.all(1, P["border"]),
            alignment=ft.Alignment.CENTER,
        )

        placeholder = ft.Container(
            content=ft.Row(
                [
                    placeholder_icon,
                    ft.Container(width=Space.md),
                    ft.Column(
                        [
                            ft.Text("No folder selected", color=P["text"], size=14,
                                    weight=ft.FontWeight.W_600, max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Container(height=2),
                            ft.Text("Pick a folder to start sharing", color=P["text_muted"],
                                    size=11, weight=ft.FontWeight.W_400, max_lines=2,
                                    overflow=ft.TextOverflow.ELLIPSIS),
                        ],
                        spacing=0, tight=True, expand=True,
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(horizontal=0, vertical=Space.sm),
            bgcolor=ft.Colors.TRANSPARENT,
        )

        divider = ft.Container(height=1, bgcolor=P["border"],
                               margin=ft.Margin.only(top=Space.md, bottom=Space.sm))

        folder_content = ft.Column(
            [folder_buttons, divider, ft.Container(expand=True), placeholder, ft.Container(expand=True)],
            spacing=0, tight=True, expand=True,
        )

    folder = SectionCard(
        P, dark=state.dark, title="Shared Folder", subtitle=None,
        padding=ft.Padding.symmetric(horizontal=Space.lg, vertical=Space.lg),
        content=folder_content,
    )

    # ============================================================
    # Layout
    # ============================================================
    CARD_HEIGHT = 235

    if is_narrow:
        cards_section = ft.Column(
            [server_card, ft.Container(height=Space.sm), folder],
            spacing=0,
            tight=True,
        )
    else:
        cards_section = ft.Row(
            [
                ft.Container(content=server_card, expand=7, height=CARD_HEIGHT),
                ft.Container(content=folder, expand=5, height=CARD_HEIGHT),
            ],
            spacing=Space.md,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )

    layout_items = banners + [hero, ft.Container(height=Space.md), cards_section]
    body_content = ft.Column(layout_items, spacing=0, tight=True)

    return page_scaffold(
        P, title="Dashboard",
        subtitle="Server and controls",
        content=body_content,
        page_width=page_width,
    )

"""Dashboard — polished, monochrome."""
from __future__ import annotations

import asyncio
import flet as ft
import os

from ..config import IS_ANDROID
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
    """Format an Android path into a short display name and a relative path."""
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
    """An icon button that copies the access URL and shows a temporary checkmark."""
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
    """An icon button that opens the access URL in the browser."""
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
    """Build the main dashboard view with server controls, access URL, and shared folder."""
    toggle_server = handlers["toggle_server"]
    is_narrow = page_width < BP.md

    # ============================================================
    # Warning banners (Android only)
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
    # Hero card — access URL + quick actions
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
    # Server card — port, interface, and start/stop controls
    # ============================================================
    # The Port field must look identical to the Interface field in both
    # the active and disabled states. To achieve this, we wrap the TextField
    # in a Row/Container structure that matches the Interface's outer Container.
    if state.server_running:
        # Disabled state: plain text inside a styled Container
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
        # Active state: TextField inside a Row (to fill width) inside a Container (for border/bg)
        port_field = ft.Container(
            content=ft.Row(
                [
                    ft.TextField(
                        value=state.port,
                        on_change=lambda e: handlers["set_port"](e.control.value),
                        height=44,
                        bgcolor=ft.Colors.TRANSPARENT,
                        color=P["text"],
                        text_style=ft.TextStyle(color=P["text"], size=15),
                        content_padding=ft.Padding.symmetric(horizontal=Space.md, vertical=0),
                        border=ft.InputBorder.NONE,
                        cursor_color=P["primary"],
                        expand=True,  # Fill the full width of the Row
                    ),
                ],
                height=46,
                expand=True,
                alignment=ft.MainAxisAlignment.START,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            height=46,
            bgcolor=P["bg"],
            border=ft.Border.all(1, P["border"]),
            border_radius=Radius.lg,
            padding=0,
            expand=True,  # Fill the full width of LabeledField
        )

    # Build the list of interface options for the popup menu.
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
        # Mobile: stack fields vertically with tighter spacing to prevent scrolling.
        port_iface_block = ft.Column(
            [
                LabeledField(P, "Port", port_field),
                ft.Container(height=Space.sm),
                LabeledField(P, "Interface", iface_control),
            ],
            spacing=0,
            tight=True,
        )
        server_content = ft.Column(
            [
                port_iface_block,
                vspace(Space.md),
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
            spacing=0,
            tight=True,
        )
    else:
        # Desktop: place port and interface side-by-side, and push buttons to the bottom.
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
            spacing=0,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            expand=True,
        )

    server_card = SectionCard(
        P, dark=state.dark, title="Server",
        subtitle="Choose interface and port, then start.",
        padding=ft.Padding.symmetric(horizontal=Space.lg, vertical=Space.lg),
        content=server_content,
    )

    # ============================================================
    # Shared folder card — folder info and action buttons
    # ============================================================

    def _folder_info_block(name, path, summary, icon):
        """A row with a folder icon and two lines of text (name and path/summary)."""
        return ft.Container(
            content=ft.Row(
                [
                    ft.Container(
                        content=ft.Icon(icon, size=24, color=P["text"]),
                        width=40,
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Container(width=8),
                    ft.Column([
                        ft.Text(name, color=P["text"], size=15,
                                weight=ft.FontWeight.W_600, max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS),
                        ft.Container(height=2),
                        ft.Text(
                            f"{path}  ·  {summary}" if path else summary,
                            color=P["text_muted"], size=12,
                            weight=ft.FontWeight.W_400, max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                            tooltip=f"{path}  ·  {summary}" if path else summary,
                        ),
                    ], spacing=0, tight=True, expand=True),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=ft.Padding.only(top=Space.sm, bottom=Space.sm),
        )

    # The action buttons are always placed side-by-side (Row) for both mobile and desktop.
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
        spacing=0,
        wrap=False,
    )

    if state.share_dir:
        folder_name, folder_path = _format_android_path(state.share_dir)
        folder_summary = state.folder_summary or "Scanning..."

        # Choose an appropriate icon based on the platform and folder type.
        if IS_ANDROID and folder_name == "Internal Storage":
            folder_icon = ft.Icons.PHONE_ANDROID_ROUNDED
        elif not IS_ANDROID and state.share_dir == str(os.path.expanduser("~")):
            folder_icon = ft.Icons.COMPUTER_ROUNDED
        else:
            folder_icon = ft.Icons.FOLDER_ROUNDED

        if is_narrow:
            folder_content = ft.Column(
                [
                    _folder_info_block(folder_name, folder_path, folder_summary, folder_icon),
                    vspace(Space.md),
                    folder_buttons,
                ],
                spacing=0,
                tight=True,
            )
        else:
            folder_content = ft.Column(
                [
                    _folder_info_block(folder_name, folder_path, folder_summary, folder_icon),
                    folder_buttons,
                ],
                spacing=0,
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                expand=True,
            )
    else:
        placeholder_icon = ft.Icons.FOLDER_OPEN_ROUNDED

        if is_narrow:
            folder_content = ft.Column(
                [
                    _folder_info_block(
                        "No folder selected",
                        "",
                        "Pick a folder to start sharing",
                        placeholder_icon,
                    ),
                    vspace(Space.md),
                    folder_buttons,
                ],
                spacing=0,
                tight=True,
            )
        else:
            folder_content = ft.Column(
                [
                    _folder_info_block(
                        "No folder selected",
                        "",
                        "Pick a folder to start sharing",
                        placeholder_icon,
                    ),
                    folder_buttons,
                ],
                spacing=0,
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                expand=True,
            )

    folder = SectionCard(
        P, dark=state.dark, title="Shared Folder",
        subtitle="Choose a folder to share over the network.",
        padding=ft.Padding.symmetric(horizontal=Space.lg, vertical=Space.lg),
        content=folder_content,
    )

    # ============================================================
    # Layout — stack on mobile, side-by-side on desktop
    # ============================================================
    if is_narrow:
        cards_section = ft.Column(
            [server_card, ft.Container(height=Space.sm), folder],
            spacing=0,
            tight=True,
        )
    else:
        # Both cards share the same fixed height for perfect horizontal alignment.
        cards_section = ft.Row(
            [
                ft.Container(content=server_card, expand=7, height=265),
                ft.Container(content=folder, expand=5, height=265),
            ],
            spacing=Space.md,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )

    layout_items = banners + [hero, ft.Container(height=Space.md), cards_section]
    body_content = ft.Column(layout_items, spacing=0, tight=True)

    return page_scaffold(
        P, title="Dashboard",
        subtitle="Server status and controls",
        content=body_content,
        page_width=page_width,
    )

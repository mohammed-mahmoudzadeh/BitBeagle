"""Shared page scaffold — consistent layout across all views."""
from __future__ import annotations

import flet as ft

from ..theme import Space, Type, BP


def page_scaffold(
    P,
    title: str,
    subtitle: str = "",
    content: ft.Control = None,
    page_width: int = 1200,
    actions: list | None = None,
    show_header: bool | None = None,
) -> ft.Control:
    """Wrap a view's content in a consistent, responsive page structure."""

    # The in-page header is shown everywhere except the phone layout (where the
    # app bar already carries the title). `page_width` is the *content* width, so
    # it can't be used to tell desktop from mobile -- the caller passes it.
    is_desktop = show_header if show_header is not None else page_width >= BP.md

    # ---- Header ----
    header = ft.Container()
    if is_desktop:
        title_col = ft.Column(
            [
                ft.Text(title, color=P["text"], **Type.headline_sm),
                ft.Text(subtitle, color=P["text_muted"], **Type.body_sm)
                if subtitle else ft.Container(),
            ],
            spacing=2,
            tight=True,
            expand=True,
        )
        header_row = ft.Row(
            [title_col, *(actions or [])],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        header = ft.Column(
            [
                header_row,
                ft.Container(
                    height=1,
                    bgcolor=P["border"],
                    margin=ft.Margin.only(top=Space.md),
                ),
                ft.Container(height=Space.lg),
            ],
            spacing=0,
            tight=True,
        )

    # ---- Body ----
    body = ft.Column(
        [
            header,
            content,
        ],
        spacing=0,
        tight=True,
    )

    # Return a fluid container. app.py will wrap this in a padded container.
    return ft.Container(content=body)

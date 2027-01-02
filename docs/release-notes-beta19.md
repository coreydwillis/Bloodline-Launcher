# Bloodline Launcher 0.1.0-beta.19

Fixed a shared settings-page layout issue that could leave a large blank area above the first section after scrolling or refreshing a page. The Compatibility page and other settings pages now retain their correct positions during relayout.

The layout snapshot check now scrolls each settings page and verifies the first section returns to the top. The previous layout failed this check on Compatibility and several other pages. The corrected build passed at both tested window sizes.

All 89 launcher tests passed. The native Windows scrollbar appearance is unchanged.

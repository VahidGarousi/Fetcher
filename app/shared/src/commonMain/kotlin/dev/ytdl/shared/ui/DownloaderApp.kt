package dev.ytdl.shared.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import dev.ytdl.shared.i18n.AppStrings
import dev.ytdl.shared.i18n.localizeDigits
import dev.ytdl.shared.i18n.stringsFor
import dev.ytdl.shared.model.AppLanguage
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.OutputMode
import dev.ytdl.shared.model.PlaylistItemDraft
import dev.ytdl.shared.model.PostAction
import dev.ytdl.shared.model.QueueView
import dev.ytdl.shared.model.SimpleQualityPreset
import dev.ytdl.shared.model.ThemeMode
import dev.ytdl.shared.model.ThemePreset
import dev.ytdl.shared.model.VideoFilter
import dev.ytdl.shared.model.deriveYouTubeThumbnail
import dev.ytdl.shared.mvi.DownloaderIntent
import dev.ytdl.shared.mvi.DownloaderState
import dev.ytdl.shared.theme.DownloaderPalette
import dev.ytdl.shared.theme.DownloaderTheme
import dev.ytdl.shared.theme.resolvePalette

@Composable
fun DownloaderApp(
    state: DownloaderState,
    onIntent: (DownloaderIntent) -> Unit,
    palette: DownloaderPalette? = null,
    systemLanguageCode: String = "en",
) {
    val activePalette = resolvePalette(
        preset = state.settings.themePreset,
        mode = state.settings.themeMode,
        omarchyPalette = palette,
    )
    val strings = stringsFor(state.settings.language, systemLanguageCode)
    val direction = if (strings.isRtl) LayoutDirection.Rtl else LayoutDirection.Ltr

    DownloaderTheme(palette = activePalette) {
        CompositionLocalProvider(LocalLayoutDirection provides direction) {
            Surface(
                modifier = Modifier.fillMaxSize(),
                color = activePalette.background,
            ) {
                BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
                    val isWide = maxWidth >= 760.dp
                    if (isWide) {
                        Row(modifier = Modifier.fillMaxSize()) {
                            Sidebar(
                                state = state,
                                strings = strings,
                                palette = activePalette,
                                onIntent = onIntent,
                            )
                            Box(
                                modifier = Modifier
                                    .width(1.dp)
                                    .fillMaxHeight()
                                    .background(activePalette.border),
                            )
                            MainWorkspace(
                                state = state,
                                strings = strings,
                                palette = activePalette,
                                isWide = true,
                                onIntent = onIntent,
                                modifier = Modifier.weight(1f).fillMaxHeight(),
                            )
                        }
                    } else {
                        Column(modifier = Modifier.fillMaxSize()) {
                            MobileHeader(
                                state = state,
                                strings = strings,
                                palette = activePalette,
                                onIntent = onIntent,
                            )
                            MainWorkspace(
                                state = state,
                                strings = strings,
                                palette = activePalette,
                                isWide = false,
                                onIntent = onIntent,
                                modifier = Modifier.weight(1f).fillMaxWidth(),
                            )
                        }
                    }
                }
            }

            if (state.addDialogOpen) {
                SingleVideoDialog(
                    state = state,
                    strings = strings,
                    palette = activePalette,
                    onIntent = onIntent,
                )
            }
            if (state.playlistDialogOpen) {
                PlaylistBatchDialog(
                    state = state,
                    strings = strings,
                    palette = activePalette,
                    onIntent = onIntent,
                )
            }
            if (state.settingsOpen) {
                SettingsDialog(
                    state = state,
                    strings = strings,
                    palette = activePalette,
                    onIntent = onIntent,
                )
            }
        }
    }
}

@Composable
private fun Sidebar(
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val useFa = state.settings.usePersianDigits
    val shape = RoundedCornerShape(palette.cornerRadiusDp.dp)

    Column(
        modifier = Modifier
            .width(236.dp)
            .fillMaxHeight()
            .background(palette.surface)
            .padding(horizontal = 14.dp, vertical = 20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        // Brand + calm Ready dot
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            modifier = Modifier.padding(horizontal = 6.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(34.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(palette.accent),
                contentAlignment = Alignment.Center,
            ) {
                Text("↓", color = palette.onAccent, fontSize = 18.sp, fontWeight = FontWeight.Bold)
            }
            Column {
                Text(strings.appTitle, color = palette.foreground, fontSize = 17.sp, fontWeight = FontWeight.Bold)
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(5.dp),
                ) {
                    Box(
                        modifier = Modifier
                            .size(6.dp)
                            .clip(CircleShape)
                            .background(if (state.daemonConnected) palette.success else palette.warning),
                    )
                    Text(
                        if (state.daemonConnected) strings.readyLabel else strings.offlineLabel,
                        color = if (state.daemonConnected) palette.success else palette.warning,
                        fontSize = 11.5.sp,
                        fontWeight = FontWeight.Medium,
                    )
                }
            }
        }

        // Calm 3-item navigation: Downloading, Done, All
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            listOf(QueueView.ACTIVE, QueueView.DONE, QueueView.ALL).forEach { view ->
                val selected = state.selectedView == view
                val count = when (view) {
                    QueueView.ACTIVE -> state.ongoingCount
                    QueueView.DONE -> state.doneCount
                    QueueView.ALL -> state.jobs.size
                }
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(shape)
                        .background(if (selected) palette.accentSoft else Color.Transparent)
                        .clickable { onIntent(DownloaderIntent.SelectView(view)) }
                        .padding(horizontal = 12.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = strings.viewNames[view] ?: view.name,
                        color = if (selected) palette.foreground else palette.muted,
                        fontSize = 13.5.sp,
                        fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                        modifier = Modifier.weight(1f),
                    )
                    Text(
                        text = localizeDigits(count.toString(), useFa),
                        color = if (selected) palette.accent else palette.dim,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Medium,
                    )
                }
            }
        }

        Spacer(Modifier.weight(1f))

        // Always 1-click-away Quick Controls (Speed + When Done)
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .clip(shape)
                .background(palette.background)
                .border(1.dp, palette.border, shape)
                .padding(10.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            QuickCycleRow(
                label = strings.speedLabel,
                value = if (state.settings.speedLimitKbps <= 0) {
                    strings.fullSpeed
                } else {
                    localizeDigits("${state.settings.speedLimitKbps / 1024.0} MB/s".replace(".0 ", " "), useFa)
                },
                palette = palette,
                onClick = {
                    val steps = listOf(0, 1024, 2048, 5120, 10240)
                    val nextIdx = (steps.indexOf(state.settings.speedLimitKbps) + 1) % steps.size
                    onIntent(DownloaderIntent.SetSpeedLimitKbps(steps[nextIdx]))
                },
            )
            QuickCycleRow(
                label = strings.whenDoneLabel,
                value = strings.postActionNames[state.settings.postAction] ?: "Notify",
                palette = palette,
                onClick = {
                    val actions = PostAction.entries
                    val next = actions[(actions.indexOf(state.settings.postAction) + 1) % actions.size]
                    onIntent(DownloaderIntent.SetPostAction(next))
                },
            )
        }

        // Downloads folder + Settings buttons
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(shape)
                .clickable { PlatformActions.openDownloadsFolder() }
                .padding(horizontal = 10.dp, vertical = 7.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text("▣", color = palette.muted, fontSize = 13.sp)
            Text(strings.downloadsFolder, color = palette.muted, fontSize = 13.sp, fontWeight = FontWeight.Medium)
        }
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(shape)
                .clickable { onIntent(DownloaderIntent.OpenSettings(true)) }
                .padding(horizontal = 10.dp, vertical = 7.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text("⚙", color = palette.muted, fontSize = 14.sp)
            Text(strings.settings, color = palette.muted, fontSize = 13.sp, fontWeight = FontWeight.Medium)
        }

        // Theme Style: Fetchly | DocBox | Omarchy
        SegmentedRow(
            options = ThemePreset.entries.map { it to (strings.themeNames[it] ?: it.name) },
            selected = state.settings.themePreset,
            palette = palette,
            onSelect = { onIntent(DownloaderIntent.SetThemePreset(it)) },
        )

        // Mode: Dark | Light
        SegmentedRow(
            options = listOf(
                ThemeMode.DARK to "☾ ${strings.modeNames[ThemeMode.DARK]}",
                ThemeMode.LIGHT to "☀ ${strings.modeNames[ThemeMode.LIGHT]}",
            ),
            selected = state.settings.themeMode,
            palette = palette,
            onSelect = { onIntent(DownloaderIntent.SetThemeMode(it)) },
        )

        // Language: EN | فارسی
        SegmentedRow(
            options = listOf(AppLanguage.EN to "EN", AppLanguage.FA to "فارسی"),
            selected = if (strings.isRtl) AppLanguage.FA else AppLanguage.EN,
            palette = palette,
            onSelect = { lang ->
                onIntent(DownloaderIntent.SetLanguage(lang))
                onIntent(DownloaderIntent.SetPersianDigits(lang == AppLanguage.FA))
            },
        )
    }
}

@Composable
private fun QuickCycleRow(
    label: String,
    value: String,
    palette: DownloaderPalette,
    onClick: () -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text(label, color = palette.muted, fontSize = 12.sp)
        Box(
            modifier = Modifier
                .clip(RoundedCornerShape(7.dp))
                .background(palette.surface)
                .border(1.dp, palette.border, RoundedCornerShape(7.dp))
                .clickable(onClick = onClick)
                .padding(horizontal = 8.dp, vertical = 4.dp),
        ) {
            Text(value, color = palette.foreground, fontSize = 11.5.sp, fontWeight = FontWeight.SemiBold)
        }
    }
}

@Composable
private fun <T> SegmentedRow(
    options: List<Pair<T, String>>,
    selected: T,
    palette: DownloaderPalette,
    onSelect: (T) -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(9.dp))
            .background(palette.background)
            .border(1.dp, palette.border, RoundedCornerShape(9.dp))
            .padding(3.dp),
        horizontalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        options.forEach { (item, label) ->
            val active = item == selected
            Box(
                modifier = Modifier
                    .weight(1f)
                    .clip(RoundedCornerShape(7.dp))
                    .background(if (active) palette.accent else Color.Transparent)
                    .clickable { onSelect(item) }
                    .padding(vertical = 6.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = label,
                    color = if (active) palette.onAccent else palette.muted,
                    fontSize = 11.sp,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
    }
}

@Composable
private fun MobileHeader(
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    onIntent: (DownloaderIntent) -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(palette.surface)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(32.dp)
                    .clip(RoundedCornerShape(9.dp))
                    .background(palette.accent),
                contentAlignment = Alignment.Center,
            ) {
                Text("↓", color = palette.onAccent, fontSize = 16.sp, fontWeight = FontWeight.Bold)
            }
            Column(modifier = Modifier.weight(1f)) {
                Text(strings.appTitle, color = palette.foreground, fontSize = 16.sp, fontWeight = FontWeight.Bold)
                Text(
                    if (state.daemonConnected) strings.readyLabel else strings.offlineLabel,
                    color = if (state.daemonConnected) palette.success else palette.warning,
                    fontSize = 11.sp,
                )
            }
            TextButton(onClick = {
                val next = if (state.settings.themeMode == ThemeMode.DARK) ThemeMode.LIGHT else ThemeMode.DARK
                onIntent(DownloaderIntent.SetThemeMode(next))
            }) {
                Text(if (state.settings.themeMode == ThemeMode.DARK) "☀" else "☾", fontSize = 16.sp)
            }
            TextButton(onClick = { onIntent(DownloaderIntent.OpenSettings(true)) }) {
                Text("⚙", fontSize = 16.sp)
            }
        }
        SegmentedRow(
            options = listOf(QueueView.ACTIVE, QueueView.DONE, QueueView.ALL).map {
                it to (strings.viewNames[it] ?: it.name)
            },
            selected = state.selectedView,
            palette = palette,
            onSelect = { onIntent(DownloaderIntent.SelectView(it)) },
        )
    }
}

@Composable
private fun MainWorkspace(
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    isWide: Boolean,
    onIntent: (DownloaderIntent) -> Unit,
    modifier: Modifier = Modifier,
) {
    val useFa = state.settings.usePersianDigits
    val cardShape = RoundedCornerShape(palette.cornerRadiusDp.dp)

    Column(
        modifier = modifier
            .padding(horizontal = if (isWide) 28.dp else 14.dp, vertical = if (isWide) 28.dp else 14.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Column(
            modifier = Modifier.fillMaxSize().widthIn(max = 800.dp),
            verticalArrangement = Arrangement.spacedBy(18.dp),
        ) {
            // Calm Hero + ONE paste box + ONE Get button
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (isWide) {
                    Text(
                        strings.heroTitle,
                        color = palette.foreground,
                        fontSize = 24.sp,
                        fontWeight = FontWeight.Bold,
                    )
                    Text(
                        strings.heroSubtitle,
                        color = palette.muted,
                        fontSize = 13.5.sp,
                    )
                    Spacer(Modifier.height(4.dp))
                }
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape((palette.cornerRadiusDp + 2).dp))
                        .background(palette.surface)
                        .border(1.dp, palette.border, RoundedCornerShape((palette.cornerRadiusDp + 2).dp))
                        .padding(start = 14.dp, end = 8.dp, top = 7.dp, bottom = 7.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Box(modifier = Modifier.weight(1f)) {
                        if (state.draft.url.isEmpty()) {
                            Text(strings.pastePlaceholder, color = palette.dim, fontSize = 14.sp)
                        }
                        BasicTextField(
                            value = state.draft.url,
                            onValueChange = { onIntent(DownloaderIntent.UpdateDraftUrl(it)) },
                            singleLine = true,
                            cursorBrush = SolidColor(palette.accent),
                            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Go),
                            keyboardActions = KeyboardActions(
                                onGo = {
                                    if (state.draft.url.isNotBlank() && !state.draft.isFetching) {
                                        onIntent(DownloaderIntent.SmartFetch)
                                    }
                                }
                            ),
                            textStyle = TextStyle(color = palette.foreground, fontSize = 14.sp),
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                    if (state.draft.url.isBlank()) {
                        TextButton(onClick = {
                            val clip = PlatformActions.readClipboardText()
                            if (!clip.isNullOrBlank()) {
                                onIntent(DownloaderIntent.UpdateDraftUrl(clip))
                            }
                        }) {
                            Text(strings.pasteButton, color = palette.muted, fontSize = 12.5.sp, fontWeight = FontWeight.Medium)
                        }
                    } else {
                        Box(
                            modifier = Modifier
                                .size(28.dp)
                                .clip(CircleShape)
                                .clickable { onIntent(DownloaderIntent.UpdateDraftUrl("")) },
                            contentAlignment = Alignment.Center,
                        ) {
                            Text("✕", color = palette.dim, fontSize = 12.sp)
                        }
                    }
                    Button(
                        onClick = { onIntent(DownloaderIntent.SmartFetch) },
                        enabled = state.draft.url.isNotBlank() && !state.draft.isFetching,
                        shape = RoundedCornerShape(10.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = palette.accent,
                            contentColor = palette.onAccent,
                        ),
                    ) {
                        if (state.draft.isFetching) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(14.dp),
                                strokeWidth = 2.dp,
                                color = palette.onAccent,
                            )
                            Spacer(Modifier.width(6.dp))
                            Text(strings.gettingButton, fontSize = 13.sp)
                        } else {
                            Text(strings.getButton, fontSize = 13.5.sp, fontWeight = FontWeight.SemiBold)
                        }
                    }
                }
            }

            if (state.errorMessage != null) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(cardShape)
                        .background(palette.dangerSoft)
                        .border(1.dp, palette.danger.copy(alpha = 0.4f), cardShape)
                        .padding(horizontal = 14.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        state.errorMessage,
                        color = palette.danger,
                        fontSize = 12.5.sp,
                        modifier = Modifier.weight(1f),
                    )
                    TextButton(onClick = { onIntent(DownloaderIntent.DismissError) }) {
                        Text("✕", color = palette.danger)
                    }
                }
            }

            // Simple list header + inline chips + Pause/Resume all
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    text = strings.viewTitles[state.selectedView] ?: "",
                    color = palette.foreground,
                    fontSize = 15.sp,
                    fontWeight = FontWeight.Bold,
                )
                Row(
                    modifier = Modifier.weight(1f).horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    listOf(
                        DownloadCategory.ALL,
                        DownloadCategory.VIDEO,
                        DownloadCategory.AUDIO,
                        DownloadCategory.PLAYLISTS,
                    ).forEach { cat ->
                        val active = state.selectedCategory == cat
                        Box(
                            modifier = Modifier
                                .clip(CircleShape)
                                .background(if (active) palette.surfaceElevated else Color.Transparent)
                                .border(1.dp, if (active) palette.accent else palette.border, CircleShape)
                                .clickable { onIntent(DownloaderIntent.SelectCategory(cat)) }
                                .padding(horizontal = 11.dp, vertical = 5.dp),
                        ) {
                            Text(
                                strings.categoryNames[cat] ?: cat.name,
                                color = if (active) palette.foreground else palette.muted,
                                fontSize = 12.sp,
                                fontWeight = if (active) FontWeight.SemiBold else FontWeight.Medium,
                            )
                        }
                    }
                }
                val hasPaused = state.jobs.any { it.status == JobStatus.PAUSED }
                if (isWide && hasPaused) {
                    TextButton(onClick = { onIntent(DownloaderIntent.ResumeAll) }) {
                        Text(strings.resumeAll, color = palette.muted, fontSize = 12.sp)
                    }
                }
                if (isWide && state.activeCount > 0) {
                    TextButton(onClick = { onIntent(DownloaderIntent.PauseAll) }) {
                        Text(strings.pauseAll, color = palette.muted, fontSize = 12.sp)
                    }
                }
            }

            // Calm search bar once queue has 2+ items
            if (state.jobs.size >= 2) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(palette.surface)
                        .border(1.dp, palette.border, RoundedCornerShape(10.dp))
                        .padding(horizontal = 12.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Text("⌕", color = palette.dim, fontSize = 14.sp)
                    Box(modifier = Modifier.weight(1f)) {
                        if (state.searchQuery.isEmpty()) {
                            Text(strings.searchPlaceholder, color = palette.dim, fontSize = 12.5.sp)
                        }
                        BasicTextField(
                            value = state.searchQuery,
                            onValueChange = { onIntent(DownloaderIntent.UpdateSearch(it)) },
                            singleLine = true,
                            cursorBrush = SolidColor(palette.accent),
                            textStyle = TextStyle(color = palette.foreground, fontSize = 12.5.sp),
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                    if (state.searchQuery.isNotEmpty()) {
                        Text(
                            "✕",
                            color = palette.dim,
                            fontSize = 11.5.sp,
                            modifier = Modifier.clickable { onIntent(DownloaderIntent.UpdateSearch("")) },
                        )
                    }
                }
            }

            // Job cards or calm empty state
            val visible = state.visibleJobs
            if (visible.isEmpty()) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(cardShape)
                        .background(palette.surface)
                        .border(1.dp, palette.border, cardShape)
                        .padding(vertical = 48.dp, horizontal = 24.dp),
                    contentAlignment = Alignment.Center,
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(strings.emptyTitle, color = palette.foreground, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                        Text(strings.emptySubtitle, color = palette.muted, fontSize = 13.sp)
                    }
                }
            } else {
                LazyColumn(
                    modifier = Modifier.weight(1f).fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    items(visible, key = { it.id }) { job ->
                        SimpleJobCard(
                            job = job,
                            strings = strings,
                            palette = palette,
                            useFa = useFa,
                            onIntent = onIntent,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun SimpleJobCard(
    job: DownloadJob,
    strings: AppStrings,
    palette: DownloaderPalette,
    useFa: Boolean,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val shape = RoundedCornerShape(palette.cornerRadiusDp.dp)
    val accentColor = when (job.status) {
        JobStatus.COMPLETED -> palette.success
        JobStatus.FAILED -> palette.danger
        JobStatus.MERGING, JobStatus.VERIFYING -> palette.warning
        JobStatus.PAUSED -> palette.dim
        else -> palette.accent
    }
    val pct = (job.progress * 100).toInt()
    val mediaPath = job.primaryMediaPath
    val canOpen = job.status == JobStatus.COMPLETED && !mediaPath.isNullOrBlank()
    val statusParts = buildList {
        add(
            job.error?.takeIf { job.status == JobStatus.FAILED }
                ?: (strings.statusNames[job.status] ?: job.status.name)
        )
        job.formattedSpeed?.let { add(localizeDigits(it, useFa)) }
        job.formattedEta?.let { add(localizeDigits(it, useFa)) }
        job.formattedSize?.let { add(localizeDigits(it, useFa)) }
        if (job.status == JobStatus.COMPLETED && job.subLangs.isNotEmpty()) {
            add("${job.subLangs.joinToString("+").uppercase()} CC")
        }
    }
    val statusText = statusParts.joinToString(" · ")

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(palette.surface)
            .border(1.dp, palette.border, shape)
            .then(
                if (canOpen && mediaPath != null) Modifier.clickable {
                    if (!PlatformActions.playFile(mediaPath)) {
                        onIntent(DownloaderIntent.ShowNotice(strings.fileNotFound))
                    }
                } else Modifier
            )
            .padding(14.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        // Real 16:9 thumbnail (falls back to clean media glyph)
        ThumbnailImage(
            url = job.resolvedThumbnailUrl,
            fallbackGlyph = when (job.category) {
                DownloadCategory.AUDIO -> "♪"
                DownloadCategory.PLAYLISTS -> "☰"
                DownloadCategory.SUBTITLES -> "CC"
                else -> "▶"
            },
            accentColor = accentColor,
            bgColor = palette.surfaceElevated,
            modifier = Modifier
                .size(width = 88.dp, height = 52.dp)
                .clip(RoundedCornerShape(9.dp)),
        )

        Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(
                text = job.title.ifBlank { job.url },
                color = palette.foreground,
                fontSize = 14.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            if (job.status != JobStatus.COMPLETED) {
                LinearProgressIndicator(
                    progress = { job.progress },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(palette.progressHeightDp.dp)
                        .clip(CircleShape),
                    color = accentColor,
                    trackColor = palette.track,
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(
                    text = statusText,
                    color = if (job.status == JobStatus.FAILED) palette.danger
                    else if (job.status == JobStatus.COMPLETED) palette.success
                    else palette.muted,
                    fontSize = 12.sp,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f),
                )
                if (job.status != JobStatus.COMPLETED) {
                    Spacer(Modifier.width(8.dp))
                    Text(
                        text = localizeDigits("$pct%", useFa),
                        color = palette.muted,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Medium,
                    )
                }
            }
        }

        // Clear, helpful actions per lifecycle state
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            when {
                canOpen && mediaPath != null -> {
                    Button(
                        onClick = {
                            if (!PlatformActions.playFile(mediaPath)) {
                                onIntent(DownloaderIntent.ShowNotice(strings.fileNotFound))
                            }
                        },
                        shape = RoundedCornerShape(9.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = palette.accentSoft,
                            contentColor = palette.accent,
                        ),
                    ) {
                        Text("▶ ${strings.play}", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                    }
                    OutlinedButton(
                        onClick = {
                            if (!PlatformActions.openFolder(mediaPath)) {
                                onIntent(DownloaderIntent.ShowNotice(strings.fileNotFound))
                            }
                        },
                        shape = RoundedCornerShape(9.dp),
                    ) {
                        Text(strings.folder, color = palette.foreground, fontSize = 12.sp)
                    }
                    Box(
                        modifier = Modifier
                            .size(32.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .clickable { onIntent(DownloaderIntent.RemoveJob(job.id)) },
                        contentAlignment = Alignment.Center,
                    ) {
                        Text("✕", color = palette.dim, fontSize = 13.sp)
                    }
                }
                job.status == JobStatus.PAUSED -> {
                    OutlinedButton(
                        onClick = { onIntent(DownloaderIntent.ResumeJob(job.id)) },
                        shape = RoundedCornerShape(9.dp),
                    ) {
                        Text(strings.resume, fontSize = 12.sp)
                    }
                    Box(
                        modifier = Modifier
                            .size(32.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .clickable { onIntent(DownloaderIntent.RemoveJob(job.id)) },
                        contentAlignment = Alignment.Center,
                    ) {
                        Text("✕", color = palette.dim, fontSize = 13.sp)
                    }
                }
                job.status == JobStatus.FAILED -> {
                    OutlinedButton(
                        onClick = { onIntent(DownloaderIntent.ResumeJob(job.id)) },
                        shape = RoundedCornerShape(9.dp),
                    ) {
                        Text(strings.retry, color = palette.warning, fontSize = 12.sp)
                    }
                    Box(
                        modifier = Modifier
                            .size(32.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .clickable { onIntent(DownloaderIntent.RemoveJob(job.id)) },
                        contentAlignment = Alignment.Center,
                    ) {
                        Text("✕", color = palette.dim, fontSize = 13.sp)
                    }
                }
                job.isActive -> {
                    OutlinedButton(
                        onClick = { onIntent(DownloaderIntent.PauseJob(job.id)) },
                        shape = RoundedCornerShape(9.dp),
                    ) {
                        Text(strings.pause, fontSize = 12.sp)
                    }
                    Box(
                        modifier = Modifier
                            .size(32.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .clickable { onIntent(DownloaderIntent.RemoveJob(job.id)) },
                        contentAlignment = Alignment.Center,
                    ) {
                        Text("✕", color = palette.dim, fontSize = 13.sp)
                    }
                }
                else -> Box(
                    modifier = Modifier
                        .size(32.dp)
                        .clip(RoundedCornerShape(8.dp))
                        .clickable { onIntent(DownloaderIntent.RemoveJob(job.id)) },
                    contentAlignment = Alignment.Center,
                ) {
                    Text("✕", color = palette.dim, fontSize = 13.sp)
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun SingleVideoDialog(
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val draft = state.draft
    val shape = RoundedCornerShape(palette.dialogRadiusDp.dp)

    AlertDialog(
        onDismissRequest = { onIntent(DownloaderIntent.CloseAddDialog) },
        containerColor = palette.surface,
        shape = shape,
        title = {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                ThumbnailImage(
                    url = draft.resolvedMedia?.thumbnailUrl ?: deriveYouTubeThumbnail(draft.url),
                    fallbackGlyph = "▶",
                    accentColor = palette.accent,
                    bgColor = palette.surfaceElevated,
                    modifier = Modifier
                        .size(width = 96.dp, height = 54.dp)
                        .clip(RoundedCornerShape(9.dp)),
                )
                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(
                        draft.resolvedMedia?.title?.ifBlank { draft.url } ?: draft.url,
                        color = palette.foreground,
                        fontSize = 15.5.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                    val durText = draft.resolvedMedia?.durationSeconds?.let { sec ->
                        val m = sec / 60
                        val s = sec % 60
                        if (m >= 60) "${m / 60}:${(m % 60).toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}"
                        else "$m:${s.toString().padStart(2, '0')}"
                    }
                    val subMeta = listOfNotNull(draft.resolvedMedia?.uploader, durText).joinToString(" · ")
                    if (subMeta.isNotBlank()) {
                        Text(subMeta, color = palette.muted, fontSize = 12.sp)
                    }
                }
            }
        },
        text = {
            Column(
                modifier = Modifier.fillMaxWidth().heightIn(max = 460.dp).verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                if (draft.isFetching) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                        modifier = Modifier.padding(vertical = 16.dp),
                    ) {
                        CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = palette.accent)
                        Text(strings.gettingButton, color = palette.muted, fontSize = 13.sp)
                    }
                }
                draft.fetchError?.let {
                    Text(it, color = palette.danger, fontSize = 12.5.sp)
                }

                // 3 big ELI5 choices
                SimpleQualityPreset.entries.forEach { preset ->
                    val selected = draft.simplePreset == preset
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .background(if (selected) palette.accentSoft else palette.background)
                            .border(if (selected) 1.5.dp else 1.dp, if (selected) palette.accent else palette.border, RoundedCornerShape(12.dp))
                            .clickable { onIntent(DownloaderIntent.SelectSimplePreset(preset)) }
                            .padding(12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Text(
                            when (preset) {
                                SimpleQualityPreset.FULL_HD -> "🎬"
                                SimpleQualityPreset.COMPACT_HD -> "📱"
                                SimpleQualityPreset.AUDIO_MP3 -> "🎧"
                            },
                            fontSize = 18.sp,
                        )
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                strings.presetTitles[preset] ?: preset.name,
                                color = palette.foreground,
                                fontSize = 13.5.sp,
                                fontWeight = FontWeight.SemiBold,
                            )
                            Text(
                                strings.presetSubtitles[preset] ?: "",
                                color = palette.muted,
                                fontSize = 11.5.sp,
                            )
                        }
                    }
                }

                // Single simple subtitles checkbox
                Row(
                    modifier = Modifier.fillMaxWidth().clickable { onIntent(DownloaderIntent.ToggleIncludeSubs(!draft.includeSubs)) },
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Checkbox(
                        checked = draft.includeSubs,
                        onCheckedChange = { onIntent(DownloaderIntent.ToggleIncludeSubs(it)) },
                    )
                    Text(strings.includeSubs, color = palette.foreground, fontSize = 13.sp)
                }

                // Progressive disclosure: More options
                TextButton(
                    onClick = { onIntent(DownloaderIntent.ToggleMoreOptions(!draft.moreOptionsOpen)) },
                ) {
                    Text(
                        "${if (draft.moreOptionsOpen) "▾" else "▸"} ${strings.moreOptions}",
                        color = palette.muted,
                        fontSize = 12.5.sp,
                        fontWeight = FontWeight.SemiBold,
                    )
                }

                if (draft.moreOptionsOpen) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .background(palette.background)
                            .border(1.dp, palette.border, RoundedCornerShape(12.dp))
                            .padding(12.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            listOf(
                                VideoFilter.ALL to strings.filterAll,
                                VideoFilter.WITH_SOUND to strings.filterWithSound,
                                VideoFilter.VIDEO_ONLY to strings.filterVideoOnly,
                            ).forEach { (f, lbl) ->
                                val on = draft.videoFilter == f
                                Box(
                                    modifier = Modifier
                                        .clip(CircleShape)
                                        .background(if (on) palette.accentSoft else palette.surface)
                                        .border(1.dp, if (on) palette.accent else palette.border, CircleShape)
                                        .clickable { onIntent(DownloaderIntent.UpdateDraftVideoFilter(f)) }
                                        .padding(horizontal = 10.dp, vertical = 4.dp),
                                ) {
                                    Text(lbl, color = if (on) palette.accent else palette.muted, fontSize = 11.5.sp)
                                }
                            }
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = draft.dualSubs, onCheckedChange = { onIntent(DownloaderIntent.ToggleDraftDualSubs(it)) })
                            Text(strings.dualSubs, color = palette.foreground, fontSize = 12.5.sp)
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = draft.embedSubs, onCheckedChange = { onIntent(DownloaderIntent.ToggleDraftEmbedSubs(it)) })
                            Text(strings.embedSubs, color = palette.foreground, fontSize = 12.5.sp)
                        }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = draft.embedChapters, onCheckedChange = { onIntent(DownloaderIntent.ToggleDraftEmbedChapters(it)) })
                            Text(strings.embedChapters, color = palette.foreground, fontSize = 12.5.sp)
                        }
                    }
                }
            }
        },
        dismissButton = {
            TextButton(onClick = { onIntent(DownloaderIntent.CloseAddDialog) }) {
                Text(strings.cancel, color = palette.muted)
            }
        },
        confirmButton = {
            Button(
                onClick = { onIntent(DownloaderIntent.SubmitDraft) },
                enabled = draft.url.isNotBlank(),
                colors = ButtonDefaults.buttonColors(containerColor = palette.accent, contentColor = palette.onAccent),
            ) {
                Text(strings.downloadButton, fontWeight = FontWeight.SemiBold)
            }
        },
    )
}

@Composable
private fun PlaylistBatchDialog(
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val pl = state.playlistDraft
    val selectedItem = pl.items.firstOrNull { it.index == pl.selectedItemIndex }

    AlertDialog(
        onDismissRequest = { onIntent(DownloaderIntent.ClosePlaylistDialog) },
        containerColor = palette.surface,
        shape = RoundedCornerShape(palette.dialogRadiusDp.dp),
        title = {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                ThumbnailImage(
                    url = pl.thumbnailUrl ?: pl.items.firstOrNull()?.thumbnailUrl,
                    fallbackGlyph = "☰",
                    accentColor = palette.playlist,
                    bgColor = palette.playlistSoft,
                    modifier = Modifier
                        .size(width = 88.dp, height = 50.dp)
                        .clip(RoundedCornerShape(9.dp)),
                )
                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text(
                        pl.title.ifBlank { strings.playlistTitle },
                        color = palette.foreground,
                        fontSize = 16.sp,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Box(
                        modifier = Modifier
                            .clip(CircleShape)
                            .background(palette.playlistSoft)
                            .padding(horizontal = 8.dp, vertical = 2.dp),
                    ) {
                        Text(
                            "${pl.selectedCount} / ${pl.items.size} ${strings.selectedSuffix}",
                            color = palette.playlist,
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                    }
                }
            }
        },
        text = {
            Column(
                modifier = Modifier.fillMaxWidth().heightIn(max = 460.dp).verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                if (pl.isLoading) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = palette.playlist)
                        Text(strings.gettingButton, color = palette.muted, fontSize = 13.sp)
                    }
                }
                pl.error?.let { Text(it, color = palette.danger, fontSize = 12.5.sp) }

                // Simple batch controls
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Checkbox(checked = pl.skipArchived, onCheckedChange = { onIntent(DownloaderIntent.TogglePlaylistSkipArchived) })
                    Text(strings.skipSaved, color = palette.muted, fontSize = 12.sp, modifier = Modifier.weight(1f))
                }

                // Detail view when user clicks a video in the playlist
                if (selectedItem != null) {
                    PlaylistItemDetailPanel(
                        item = selectedItem,
                        total = pl.items.size,
                        strings = strings,
                        palette = palette,
                        onIntent = onIntent,
                    )
                } else {
                    pl.items.forEach { item ->
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(palette.background)
                                .border(1.dp, if (item.isCustomOverride) palette.accent else palette.border, RoundedCornerShape(10.dp))
                                .clickable { onIntent(DownloaderIntent.SelectPlaylistItemDetail(item.index)) }
                                .padding(horizontal = 10.dp, vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            Checkbox(
                                checked = item.checked,
                                onCheckedChange = { onIntent(DownloaderIntent.TogglePlaylistItemChecked(item.index)) },
                            )
                            ThumbnailImage(
                                url = item.thumbnailUrl ?: deriveYouTubeThumbnail(item.url),
                                fallbackGlyph = if (item.preset == SimpleQualityPreset.AUDIO_MP3) "♪" else "▶",
                                accentColor = palette.accent,
                                bgColor = palette.surfaceElevated,
                                modifier = Modifier
                                    .size(width = 64.dp, height = 36.dp)
                                    .clip(RoundedCornerShape(6.dp)),
                            )
                            Column(modifier = Modifier.weight(1f)) {
                                Text(item.title.ifBlank { item.url }, color = palette.foreground, fontSize = 13.sp, fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                Text(
                                    strings.presetTitles[item.preset] ?: item.preset.name,
                                    color = if (item.isCustomOverride) palette.accent else palette.muted,
                                    fontSize = 11.sp,
                                )
                            }
                            Text(strings.customize, color = palette.accent, fontSize = 11.5.sp, fontWeight = FontWeight.SemiBold)
                        }
                    }
                }
            }
        },
        dismissButton = {
            TextButton(onClick = { onIntent(DownloaderIntent.ClosePlaylistDialog) }) {
                Text(strings.cancel, color = palette.muted)
            }
        },
        confirmButton = {
            Button(
                onClick = { onIntent(DownloaderIntent.SubmitPlaylist) },
                enabled = pl.selectedCount > 0,
                colors = ButtonDefaults.buttonColors(containerColor = palette.accent, contentColor = palette.onAccent),
            ) {
                Text("${strings.downloadButton} (${pl.selectedCount})", fontWeight = FontWeight.SemiBold)
            }
        },
    )
}

@Composable
private fun PlaylistItemDetailPanel(
    item: PlaylistItemDraft,
    total: Int,
    strings: AppStrings,
    palette: DownloaderPalette,
    onIntent: (DownloaderIntent) -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(palette.background)
            .border(1.dp, palette.accent, RoundedCornerShape(12.dp))
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween, modifier = Modifier.fillMaxWidth()) {
            Text("${strings.playlistItemDetail} (${item.index + 1} / $total)", color = palette.foreground, fontSize = 13.5.sp, fontWeight = FontWeight.Bold)
            TextButton(onClick = { onIntent(DownloaderIntent.SelectPlaylistItemDetail(null)) }) {
                Text(strings.done, color = palette.accent, fontSize = 12.sp)
            }
        }
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            ThumbnailImage(
                url = item.thumbnailUrl ?: deriveYouTubeThumbnail(item.url),
                fallbackGlyph = if (item.preset == SimpleQualityPreset.AUDIO_MP3) "♪" else "▶",
                accentColor = palette.accent,
                bgColor = palette.surfaceElevated,
                modifier = Modifier
                    .size(width = 88.dp, height = 50.dp)
                    .clip(RoundedCornerShape(8.dp)),
            )
            Text(
                item.title.ifBlank { item.url },
                color = palette.muted,
                fontSize = 12.sp,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
        }
        SimpleQualityPreset.entries.forEach { preset ->
            val on = item.preset == preset
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(9.dp))
                    .background(if (on) palette.accentSoft else palette.surface)
                    .border(1.dp, if (on) palette.accent else palette.border, RoundedCornerShape(9.dp))
                    .clickable { onIntent(DownloaderIntent.SetPlaylistItemPreset(item.index, preset)) }
                    .padding(10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(strings.presetTitles[preset] ?: preset.name, color = palette.foreground, fontSize = 12.5.sp, fontWeight = FontWeight.Medium)
            }
        }
        Row(
            modifier = Modifier.fillMaxWidth().clickable { onIntent(DownloaderIntent.TogglePlaylistItemSubs(item.index)) },
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Checkbox(checked = item.includeSubs, onCheckedChange = { onIntent(DownloaderIntent.TogglePlaylistItemSubs(item.index)) })
            Text(strings.includeSubs, color = palette.foreground, fontSize = 12.5.sp)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun SettingsDialog(
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val settings = state.settings
    AlertDialog(
        onDismissRequest = { onIntent(DownloaderIntent.OpenSettings(false)) },
        containerColor = palette.surface,
        shape = RoundedCornerShape(palette.dialogRadiusDp.dp),
        title = {
            Text(strings.settings, color = palette.foreground, fontSize = 18.sp, fontWeight = FontWeight.Bold)
        },
        text = {
            Column(
                modifier = Modifier.fillMaxWidth().heightIn(max = 460.dp).verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text(strings.appearanceSection, color = palette.accent, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                SegmentedRow(
                    options = ThemePreset.entries.map { it to (strings.themeNames[it] ?: it.name) },
                    selected = settings.themePreset,
                    palette = palette,
                    onSelect = { onIntent(DownloaderIntent.SetThemePreset(it)) },
                )
                SegmentedRow(
                    options = ThemeMode.entries.map { it to (strings.modeNames[it] ?: it.name) },
                    selected = settings.themeMode,
                    palette = palette,
                    onSelect = { onIntent(DownloaderIntent.SetThemeMode(it)) },
                )
                SegmentedRow(
                    options = listOf(AppLanguage.EN to "English", AppLanguage.FA to "فارسی"),
                    selected = if (strings.isRtl) AppLanguage.FA else AppLanguage.EN,
                    palette = palette,
                    onSelect = { lang ->
                        onIntent(DownloaderIntent.SetLanguage(lang))
                        onIntent(DownloaderIntent.SetPersianDigits(lang == AppLanguage.FA))
                    },
                )

                HorizontalDivider(color = palette.border)
                Text(strings.speedSection, color = palette.accent, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                OutlinedTextField(
                    value = settings.speedLimitKbps.toString(),
                    onValueChange = { onIntent(DownloaderIntent.SetSpeedLimitKbps(it.toIntOrNull() ?: 0)) },
                    label = { Text(strings.speedLimitLabel) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(strings.autoRetryLabel, color = palette.foreground, fontSize = 13.sp, modifier = Modifier.weight(1f))
                    Switch(checked = settings.autoRetry, onCheckedChange = { onIntent(DownloaderIntent.ToggleAutoRetry(it)) })
                }

                HorizontalDivider(color = palette.border)
                Text(strings.whenDoneSection, color = palette.accent, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    PostAction.entries.forEach { action ->
                        val selected = settings.postAction == action
                        Box(
                            modifier = Modifier
                                .clip(CircleShape)
                                .background(if (selected) palette.accent else palette.background)
                                .border(1.dp, if (selected) palette.accent else palette.border, CircleShape)
                                .clickable { onIntent(DownloaderIntent.SetPostAction(action)) }
                                .padding(horizontal = 11.dp, vertical = 6.dp),
                        ) {
                            Text(
                                strings.postActionNames[action] ?: action.name,
                                color = if (selected) palette.onAccent else palette.muted,
                                fontSize = 11.5.sp,
                                fontWeight = FontWeight.SemiBold,
                            )
                        }
                    }
                }

                OutlinedTextField(
                    value = settings.proxyUrl,
                    onValueChange = { onIntent(DownloaderIntent.SetProxyUrl(it)) },
                    label = { Text(strings.proxyLabel) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        },
        confirmButton = {
            Button(
                onClick = { onIntent(DownloaderIntent.OpenSettings(false)) },
                colors = ButtonDefaults.buttonColors(containerColor = palette.accent, contentColor = palette.onAccent),
            ) {
                Text(strings.done, fontWeight = FontWeight.SemiBold)
            }
        },
    )
}

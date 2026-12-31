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
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.windowInsetsPadding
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
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.foundation.Canvas
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import dev.ytdl.shared.i18n.AppStrings
import dev.ytdl.shared.i18n.localizeDigits
import dev.ytdl.shared.i18n.stringsFor
import dev.ytdl.shared.model.AppLanguage
import dev.ytdl.shared.model.AudioFormatOption
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.OutputMode
import dev.ytdl.shared.model.PlaylistItemDraft
import dev.ytdl.shared.model.PostAction
import dev.ytdl.shared.model.QueueView
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.SimpleQualityPreset
import dev.ytdl.shared.model.ThemeMode
import dev.ytdl.shared.model.VideoFilter
import dev.ytdl.shared.model.VideoFormatOption
import dev.ytdl.shared.model.deriveYouTubeThumbnail
import dev.ytdl.shared.model.detectPlatform
import dev.ytdl.shared.model.formatBytes
import dev.ytdl.shared.model.platformDisplayLabel
import dev.ytdl.shared.mvi.DownloaderIntent
import dev.ytdl.shared.mvi.DownloaderState
import dev.ytdl.shared.theme.DownloaderPalette
import dev.ytdl.shared.theme.DownloaderTheme
import dev.ytdl.shared.theme.fetchlyPalette
import dev.ytdl.shared.theme.vazirmatnFontFamily

@Composable
private fun FetchlyLogoMark(sizeDp: androidx.compose.ui.unit.Dp) {
    Canvas(modifier = Modifier.size(sizeDp)) {
        val w = size.width
        val h = size.height
        val corner = CornerRadius(w * 0.27f, h * 0.27f)
        drawRoundRect(
            brush = Brush.linearGradient(
                colors = listOf(
                    Color(0xFF4F46E5),
                    Color(0xFF6D28D9),
                    Color(0xFF0284C7),
                ),
            ),
            cornerRadius = corner,
        )
        drawRoundRect(
            color = Color.White.copy(alpha = 0.24f),
            cornerRadius = corner,
            style = Stroke(width = w * 0.03f),
        )
        val arrowPath = Path().apply {
            moveTo(w * 0.50f, h * 0.24f)
            lineTo(w * 0.50f, h * 0.58f)
            moveTo(w * 0.34f, h * 0.43f)
            lineTo(w * 0.50f, h * 0.59f)
            lineTo(w * 0.66f, h * 0.43f)
        }
        drawPath(
            path = arrowPath,
            color = Color.White,
            style = Stroke(width = w * 0.105f, cap = StrokeCap.Round, join = StrokeJoin.Round),
        )
        val trayPath = Path().apply {
            moveTo(w * 0.27f, h * 0.66f)
            cubicTo(w * 0.27f, h * 0.74f, w * 0.33f, h * 0.77f, w * 0.40f, h * 0.77f)
            lineTo(w * 0.60f, h * 0.77f)
            cubicTo(w * 0.67f, h * 0.77f, w * 0.73f, h * 0.74f, w * 0.73f, h * 0.66f)
        }
        drawPath(
            path = trayPath,
            color = Color(0xFFE0F2FE),
            style = Stroke(width = w * 0.088f, cap = StrokeCap.Round),
        )
    }
}

@Composable
fun DownloaderApp(
    state: DownloaderState,
    onIntent: (DownloaderIntent) -> Unit,
    palette: DownloaderPalette? = null,
    systemLanguageCode: String = "en",
    showTraySettings: Boolean = false,
) {
    val activePalette = fetchlyPalette(state.settings.themeMode)
    val strings = stringsFor(state.settings.language, systemLanguageCode)
    val direction = if (strings.isRtl) LayoutDirection.Rtl else LayoutDirection.Ltr

    DownloaderTheme(palette = activePalette, usePersianFont = strings.isRtl) {
        CompositionLocalProvider(LocalLayoutDirection provides direction) {
            Surface(
                modifier = Modifier.fillMaxSize(),
                color = activePalette.background,
            ) {
                BoxWithConstraints(
                    modifier = Modifier
                        .fillMaxSize()
                        .windowInsetsPadding(WindowInsets.safeDrawing),
                ) {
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
                    showTraySettings = showTraySettings,
                    onIntent = onIntent,
                )
            }
            if (state.updatesDialogOpen) {
                UpdatesDialog(
                    state = state,
                    strings = strings,
                    palette = activePalette,
                    onIntent = onIntent,
                )
            }
            if (state.reportDialogOpen) {
                ReportBugDialog(
                    state = state,
                    strings = strings,
                    palette = activePalette,
                    onIntent = onIntent,
                )
            }
            state.pendingCodecInstall?.let { comp ->
                AlertDialog(
                    onDismissRequest = { onIntent(DownloaderIntent.RequestCodecInstall(null)) },
                    containerColor = activePalette.surface,
                    shape = RoundedCornerShape(activePalette.dialogRadiusDp.dp),
                    title = {
                        Text(
                            "${strings.confirmInstallTitle} (${comp.label})",
                            color = activePalette.foreground,
                            fontSize = 16.sp,
                            fontWeight = FontWeight.Bold,
                        )
                    },
                    text = {
                        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Text(comp.reason, color = activePalette.foreground, fontSize = 13.sp)
                            Text(strings.confirmInstallHint, color = activePalette.muted, fontSize = 12.sp)
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(9.dp))
                                    .background(activePalette.background)
                                    .border(1.dp, activePalette.border, RoundedCornerShape(9.dp))
                                    .padding(horizontal = 12.dp, vertical = 9.dp),
                            ) {
                                Text(
                                    comp.installCommand,
                                    color = activePalette.accent,
                                    fontSize = 11.5.sp,
                                    fontFamily = FontFamily.Monospace,
                                )
                            }
                        }
                    },
                    dismissButton = {
                        TextButton(onClick = { onIntent(DownloaderIntent.RequestCodecInstall(null)) }) {
                            Text(strings.cancel, color = activePalette.muted)
                        }
                    },
                    confirmButton = {
                        Button(
                            onClick = { onIntent(DownloaderIntent.ConfirmCodecInstall(comp)) },
                            colors = ButtonDefaults.buttonColors(
                                containerColor = activePalette.accent,
                                contentColor = activePalette.onAccent,
                            ),
                        ) {
                            Text(strings.confirmInstallAction, fontWeight = FontWeight.SemiBold)
                        }
                    },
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
            FetchlyLogoMark(sizeDp = 36.dp)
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

        // Downloads folder + Updates + Settings buttons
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
                .clickable {
                    onIntent(DownloaderIntent.OpenUpdatesDialog(true))
                }
                .padding(horizontal = 10.dp, vertical = 7.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text("↻", color = palette.muted, fontSize = 14.sp)
            Text(
                strings.updatesNavLabel,
                color = palette.muted,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
                modifier = Modifier.weight(1f),
            )
            if (state.updateStatus.hasAnyUpdate) {
                Box(
                    modifier = Modifier
                        .size(7.dp)
                        .clip(CircleShape)
                        .background(palette.accent),
                )
            }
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
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(shape)
                .clickable { onIntent(DownloaderIntent.OpenReportDialog(true)) }
                .padding(horizontal = 10.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text("⚑", color = palette.dim, fontSize = 13.sp)
            Text(strings.reportBugLabel, color = palette.dim, fontSize = 12.5.sp, fontWeight = FontWeight.Medium)
        }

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
        val persianFont = vazirmatnFontFamily()
        options.forEach { (item, label) ->
            val active = item == selected
            val hasPersian = label.any { it in '\u0600'..'\u06FF' }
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
                    fontFamily = if (hasPersian) persianFont else null,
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
            FetchlyLogoMark(sizeDp = 32.dp)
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
                        textStyle = TextStyle(color = palette.foreground, fontSize = 14.5.sp),
                        modifier = Modifier
                            .weight(1f)
                            .heightIn(min = 44.dp),
                        decorationBox = { innerTextField ->
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(vertical = 10.dp),
                                contentAlignment = Alignment.CenterStart,
                            ) {
                                if (state.draft.url.isEmpty()) {
                                    Text(strings.pastePlaceholder, color = palette.dim, fontSize = 14.5.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                }
                                innerTextField()
                            }
                        },
                    )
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

            if (state.pendingCrashBanner != null) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(cardShape)
                        .background(palette.warningSoft)
                        .border(1.dp, palette.warning.copy(alpha = 0.45f), cardShape)
                        .padding(horizontal = 14.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Text(strings.crashBannerTitle, color = palette.foreground, fontSize = 12.5.sp, modifier = Modifier.weight(1f))
                    OutlinedButton(
                        onClick = {
                            onIntent(DownloaderIntent.OpenReportDialog(true, state.pendingCrashBanner))
                            onIntent(DownloaderIntent.DismissCrashBanner)
                        },
                        shape = RoundedCornerShape(8.dp),
                    ) {
                        Text(strings.reviewAndReport, color = palette.warning, fontSize = 11.5.sp, fontWeight = FontWeight.SemiBold)
                    }
                    TextButton(onClick = { onIntent(DownloaderIntent.DismissCrashBanner) }) {
                        Text("✕", color = palette.muted)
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

            // Calm in-app update banner when app or yt-dlp engine has a newer release (or self-update active)
            val appProg = state.appUpdateProgress
            if ((!state.updateBannerDismissed && state.updateStatus.hasAnyUpdate) || appProg.isActive || appProg.restartRequired) {
                val up = state.updateStatus
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(cardShape)
                        .background(palette.accentSoft)
                        .border(1.dp, palette.accent.copy(alpha = 0.45f), cardShape)
                        .padding(horizontal = 14.dp, vertical = 10.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            val headline = when {
                                appProg.isActive || appProg.restartRequired ->
                                    appProg.message.ifBlank { "${strings.appUpdateTitle}…" }
                                else -> buildList {
                                    if (up.appUpdateAvailable && up.appLatest != null) {
                                        add("${strings.appUpdateTitle} v${up.appLatest}")
                                    }
                                    if (up.engineUpdateAvailable && up.engineLatest != null) {
                                        add("${strings.engineUpdateTitle} ${up.engineLatest}")
                                    }
                                }.joinToString(" · ")
                            }
                            Text(
                                headline,
                                color = palette.foreground,
                                fontSize = 13.sp,
                                fontWeight = FontWeight.SemiBold,
                            )
                            val subline = if (appProg.isActive && appProg.totalBytes != null && appProg.totalBytes > 0L) {
                                val done = formatBytes(appProg.downloadedBytes) ?: "0 B"
                                val tot = formatBytes(appProg.totalBytes) ?: "?"
                                val speedText = if (appProg.speedBps > 0) " · ${formatBytes(appProg.speedBps.toLong()) ?: "0 B"}/s" else ""
                                localizeDigits("$done / $tot$speedText", useFa)
                            } else if (appProg.restartRequired) {
                                "Verified SHA-256 · safe atomic update ready."
                            } else {
                                strings.apiChangedTitle
                            }
                            Text(
                                subline,
                                color = palette.muted,
                                fontSize = 11.5.sp,
                            )
                        }
                        if (up.engineUpdateAvailable && !appProg.isActive && !appProg.restartRequired) {
                            Button(
                                onClick = { onIntent(DownloaderIntent.UpdateEngine) },
                                enabled = !state.isUpdatingEngine,
                                shape = RoundedCornerShape(9.dp),
                                colors = ButtonDefaults.buttonColors(
                                    containerColor = palette.accent,
                                    contentColor = palette.onAccent,
                                ),
                            ) {
                                Text(
                                    if (state.isUpdatingEngine) strings.updatingEngineLabel else strings.updateEngineButton,
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.SemiBold,
                                )
                            }
                        }
                        when {
                            appProg.restartRequired -> Button(
                                onClick = { onIntent(DownloaderIntent.RestartApp) },
                                shape = RoundedCornerShape(9.dp),
                                colors = ButtonDefaults.buttonColors(
                                    containerColor = palette.accent,
                                    contentColor = palette.onAccent,
                                ),
                            ) {
                                Text(strings.restartNowButton, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                            }
                            appProg.isActive -> OutlinedButton(
                                onClick = { onIntent(DownloaderIntent.CancelAppUpdate) },
                                shape = RoundedCornerShape(9.dp),
                            ) {
                                Text(strings.cancelUpdateButton, color = palette.foreground, fontSize = 12.sp)
                            }
                            up.appUpdateAvailable -> OutlinedButton(
                                onClick = { onIntent(DownloaderIntent.StartAppUpdate) },
                                shape = RoundedCornerShape(9.dp),
                            ) {
                                Text(strings.downloadUpdateButton, color = palette.foreground, fontSize = 12.sp)
                            }
                        }
                        if (!appProg.isActive) {
                            Box(
                                modifier = Modifier
                                    .size(26.dp)
                                    .clip(CircleShape)
                                    .clickable { onIntent(DownloaderIntent.DismissUpdateBanner) },
                                contentAlignment = Alignment.Center,
                            ) {
                                Text("✕", color = palette.muted, fontSize = 12.sp)
                            }
                        }
                    }
                    if (appProg.isActive) {
                        val frac = appProg.fraction
                        if (frac != null && appProg.phase == "downloading") {
                            LinearProgressIndicator(
                                progress = { frac },
                                modifier = Modifier.fillMaxWidth().height(4.dp).clip(CircleShape),
                                color = palette.accent,
                                trackColor = palette.track,
                            )
                        } else {
                            LinearProgressIndicator(
                                modifier = Modifier.fillMaxWidth().height(4.dp).clip(CircleShape),
                                color = palette.accent,
                                trackColor = palette.track,
                            )
                        }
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
                        DownloadCategory.IMAGES,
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
                        .padding(horizontal = 12.dp, vertical = 2.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Text("⌕", color = palette.dim, fontSize = 15.sp)
                    BasicTextField(
                        value = state.searchQuery,
                        onValueChange = { onIntent(DownloaderIntent.UpdateSearch(it)) },
                        singleLine = true,
                        cursorBrush = SolidColor(palette.accent),
                        textStyle = TextStyle(color = palette.foreground, fontSize = 13.5.sp),
                        modifier = Modifier
                            .weight(1f)
                            .heightIn(min = 38.dp),
                        decorationBox = { innerTextField ->
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(vertical = 8.dp),
                                contentAlignment = Alignment.CenterStart,
                            ) {
                                if (state.searchQuery.isEmpty()) {
                                    Text(strings.searchPlaceholder, color = palette.dim, fontSize = 13.5.sp)
                                }
                                innerTextField()
                            }
                        },
                    )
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
    val openablePath = if (job.status == JobStatus.COMPLETED) {
        job.primaryMediaPath?.takeIf { it.isNotBlank() }
    } else {
        null
    }
    val errLower = job.error.orEmpty().lowercase()
    val isAuthFailure = job.status == JobStatus.FAILED && (
        errLower.contains("sign in to confirm") ||
            errLower.contains("not a bot") ||
            errLower.contains("cookies-from-browser") ||
            errLower.contains("login required")
        )
    val isOutdatedFailure = job.status == JobStatus.FAILED && (
        errLower.contains("unable to extract") ||
            errLower.contains("nsig") ||
            errLower.contains("player response") ||
            errLower.contains("403 forbidden")
        )
    val friendlyError = when {
        isAuthFailure -> "${strings.authNeededTitle} — ${strings.browserCookiesHint}"
        isOutdatedFailure -> strings.apiChangedTitle
        job.status == JobStatus.FAILED && errLower.contains("429") -> "Rate-limited by site — wait a moment and retry."
        job.status == JobStatus.FAILED -> job.error?.takeIf { it.isNotBlank() }
        else -> null
    }
    val statusParts = buildList {
        add(
            friendlyError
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

    val actionsContent: @Composable () -> Unit = {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            when {
                openablePath != null -> {
                    Button(
                        onClick = {
                            if (!PlatformActions.playFile(openablePath)) {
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
                            if (!PlatformActions.openFolder(openablePath)) {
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
                    if (isAuthFailure) {
                        Button(
                            onClick = { onIntent(DownloaderIntent.OpenSettings(true)) },
                            shape = RoundedCornerShape(9.dp),
                            colors = ButtonDefaults.buttonColors(
                                containerColor = palette.warningSoft,
                                contentColor = palette.warning,
                            ),
                        ) {
                            Text("Cookies", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                        }
                    } else if (isOutdatedFailure) {
                        Button(
                            onClick = { onIntent(DownloaderIntent.OpenUpdatesDialog(true)) },
                            shape = RoundedCornerShape(9.dp),
                            colors = ButtonDefaults.buttonColors(
                                containerColor = palette.accentSoft,
                                contentColor = palette.accent,
                            ),
                        ) {
                            Text(strings.updatesNavLabel, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                        }
                    }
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

    val infoBlock: @Composable (Modifier) -> Unit = { mod ->
        Column(modifier = mod, verticalArrangement = Arrangement.spacedBy(6.dp)) {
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
    }

    val thumbBlock: @Composable () -> Unit = {
        ThumbnailImage(
            url = job.resolvedThumbnailUrl,
            fallbackGlyph = when (job.category) {
                DownloadCategory.AUDIO -> "♪"
                DownloadCategory.IMAGES -> "🖼"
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
    }

    BoxWithConstraints(
        modifier = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(palette.surface)
            .border(1.dp, palette.border, shape)
            .then(
                if (openablePath != null) Modifier.clickable {
                    if (!PlatformActions.playFile(openablePath)) {
                        onIntent(DownloaderIntent.ShowNotice(strings.fileNotFound))
                    }
                } else Modifier
            )
            .padding(14.dp),
    ) {
        if (maxWidth < 520.dp) {
            Column(
                modifier = Modifier.fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    thumbBlock()
                    infoBlock(Modifier.weight(1f))
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.End,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    actionsContent()
                }
            }
        } else {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                thumbBlock()
                infoBlock(Modifier.weight(1f))
                actionsContent()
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
    val useFa = state.settings.usePersianDigits
    val shape = RoundedCornerShape(palette.dialogRadiusDp.dp)
    val media = draft.resolvedMedia
    val showVideoColumn = draft.outputMode == OutputMode.MERGE || draft.outputMode == OutputMode.BOTH
    val filteredVideos = draft.filteredVideos
    val sortedAudios = draft.sortedAudios
    val recommendedVideoId = filteredVideos.firstOrNull { !it.hasDrm }?.formatId
    val selectedSubs = draft.subLangs
        .split(',')
        .map { it.trim() }
        .filter { it.isNotEmpty() }
        .toSet()

    val durText = media?.durationSeconds?.let { sec ->
        val m = sec / 60
        val s = sec % 60
        if (m >= 60) "${m / 60}:${(m % 60).toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}"
        else "$m:${s.toString().padStart(2, '0')}"
    }
    val estSize = formatBytes(draft.estimatedBytes)
    val container = draft.estimatedContainer

    Dialog(
        onDismissRequest = { onIntent(DownloaderIntent.CloseAddDialog) },
        properties = DialogProperties(usePlatformDefaultWidth = false),
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth(0.94f)
                .widthIn(max = 920.dp)
                .heightIn(max = 780.dp)
                .border(1.dp, palette.border, shape),
            color = palette.surface,
            shape = shape,
        ) {
            BoxWithConstraints {
                val isDialogWide = maxWidth >= 660.dp
                Column(modifier = Modifier.fillMaxWidth()) {
                    // Scrollable body
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .weight(1f, fill = false)
                            .verticalScroll(rememberScrollState())
                            .padding(horizontal = if (isDialogWide) 20.dp else 16.dp, vertical = 14.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        // Header: Thumbnail + Metadata Badges + Title + URL + Close
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(14.dp),
                        ) {
                            ThumbnailImage(
                                url = media?.thumbnailUrl ?: deriveYouTubeThumbnail(draft.url),
                                fallbackGlyph = "▶",
                                accentColor = palette.accent,
                                bgColor = palette.surfaceElevated,
                                modifier = Modifier
                                    .size(
                                        width = if (isDialogWide) 128.dp else 92.dp,
                                        height = if (isDialogWide) 72.dp else 52.dp,
                                    )
                                    .clip(RoundedCornerShape(10.dp)),
                            )
                            Column(
                                modifier = Modifier.weight(1f),
                                verticalArrangement = Arrangement.spacedBy(5.dp),
                            ) {
                                Row(
                                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                ) {
                                    val platLabel = platformDisplayLabel(media?.platform ?: detectPlatform(draft.url))
                                    DialogPill(
                                        text = localizeDigits(
                                            listOfNotNull(platLabel, durText).joinToString(" · "),
                                            useFa,
                                        ),
                                        bg = palette.accentSoft,
                                        fg = palette.accent,
                                    )
                                    if (media != null && media.images.isNotEmpty()) {
                                        DialogPill(
                                            text = localizeDigits("${media.images.size} ${if (media.images.size == 1) "image" else "images"}", useFa),
                                            bg = palette.successSoft,
                                            fg = palette.success,
                                        )
                                    }
                                    if (media != null && media.chaptersCount > 0) {
                                        DialogPill(
                                            text = localizeDigits("${media.chaptersCount} ${strings.chaptersChip}", useFa),
                                            bg = palette.playlistSoft,
                                            fg = palette.playlist,
                                        )
                                    }
                                    if (media != null && media.videos.any { it.isHighCompat } && draft.rankingProfile == RankingProfile.COMPATIBILITY) {
                                        DialogPill(
                                            text = "MP4 · H.264",
                                            bg = palette.successSoft,
                                            fg = palette.success,
                                        )
                                    }
                                }
                                Text(
                                    text = media?.title?.ifBlank { draft.url } ?: draft.url,
                                    color = palette.foreground,
                                    fontSize = if (isDialogWide) 17.sp else 15.sp,
                                    fontWeight = FontWeight.Bold,
                                    maxLines = 2,
                                    overflow = TextOverflow.Ellipsis,
                                )
                                val metaLine = listOfNotNull(
                                    media?.uploader?.takeIf { it.isNotBlank() },
                                    draft.url.takeIf { it.isNotBlank() },
                                ).joinToString(" · ")
                                Text(
                                    text = metaLine,
                                    color = palette.muted,
                                    fontSize = 11.5.sp,
                                    fontFamily = FontFamily.Monospace,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                )
                            }
                            Box(
                                modifier = Modifier
                                    .size(32.dp)
                                    .clip(RoundedCornerShape(8.dp))
                                    .background(palette.background)
                                    .border(1.dp, palette.border, RoundedCornerShape(8.dp))
                                    .clickable { onIntent(DownloaderIntent.CloseAddDialog) },
                                contentAlignment = Alignment.Center,
                            ) {
                                Text("✕", color = palette.muted, fontSize = 13.sp, fontWeight = FontWeight.Bold)
                            }
                        }

                        if (draft.isFetching) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(12.dp))
                                    .background(palette.background)
                                    .border(1.dp, palette.border, RoundedCornerShape(12.dp))
                                    .padding(horizontal = 16.dp, vertical = 20.dp),
                            ) {
                                CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = palette.accent)
                                Text(strings.gettingButton, color = palette.muted, fontSize = 13.sp)
                            }
                        }
                        draft.fetchError?.let { rawErr ->
                            val isAuth = draft.suggestCookies || draft.fetchErrorKind == "auth_required"
                            val isOutdated = draft.suggestEngineUpdate || draft.fetchErrorKind == "engine_outdated"
                            val bannerColor = if (isAuth) palette.warning else palette.danger
                            val bannerBg = if (isAuth) palette.warningSoft else palette.dangerSoft
                            val headline = when {
                                isAuth -> strings.authNeededTitle
                                isOutdated -> strings.apiChangedTitle
                                else -> rawErr
                            }
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(12.dp))
                                    .background(bannerBg)
                                    .border(1.dp, bannerColor.copy(alpha = 0.45f), RoundedCornerShape(12.dp))
                                    .padding(12.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                Text(headline, color = bannerColor, fontSize = 13.sp, fontWeight = FontWeight.Bold)
                                draft.fetchErrorHint?.takeIf { it.isNotBlank() }?.let { hint ->
                                    Text(hint, color = palette.foreground, fontSize = 12.sp)
                                }
                                if (isAuth) {
                                    Text(strings.browserCookiesLabel, color = palette.muted, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                                    FlowRow(
                                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                                        verticalArrangement = Arrangement.spacedBy(6.dp),
                                    ) {
                                        listOf("" to strings.browserCookiesNone, "chrome" to "Chrome", "firefox" to "Firefox", "chromium" to "Chromium", "brave" to "Brave", "edge" to "Edge").forEach { (id, label) ->
                                            val active = state.updateStatus.cookiesFromBrowser == id
                                            ToggleChip(
                                                label = if (active && id.isNotEmpty()) "✓ $label" else label,
                                                active = active,
                                                palette = palette,
                                                accentColor = palette.accent,
                                                onClick = { onIntent(DownloaderIntent.SetBrowserCookies(id)) },
                                            )
                                        }
                                    }
                                }
                                FlowRow(
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                    verticalArrangement = Arrangement.spacedBy(6.dp),
                                ) {
                                    if (isOutdated || isAuth) {
                                        Button(
                                            onClick = { onIntent(DownloaderIntent.UpdateEngine) },
                                            enabled = !state.isUpdatingEngine,
                                            shape = RoundedCornerShape(8.dp),
                                            colors = ButtonDefaults.buttonColors(
                                                containerColor = palette.accent,
                                                contentColor = palette.onAccent,
                                            ),
                                        ) {
                                            Text(
                                                if (state.isUpdatingEngine) strings.updatingEngineLabel else strings.updateEngineButton,
                                                fontSize = 11.5.sp,
                                                fontWeight = FontWeight.SemiBold,
                                            )
                                        }
                                    }
                                    OutlinedButton(
                                        onClick = { onIntent(DownloaderIntent.FetchUrl) },
                                        enabled = !draft.isFetching,
                                        shape = RoundedCornerShape(8.dp),
                                    ) {
                                        Text(strings.retry, color = palette.foreground, fontSize = 11.5.sp)
                                    }
                                    TextButton(
                                        onClick = { onIntent(DownloaderIntent.ToggleRawFetchError(!draft.showRawFetchError)) },
                                    ) {
                                        Text(
                                            "${if (draft.showRawFetchError) "▾" else "▸"} ${strings.technicalDetails}",
                                            color = palette.muted,
                                            fontSize = 11.5.sp,
                                        )
                                    }
                                }
                                if (draft.showRawFetchError) {
                                    Text(
                                        rawErr,
                                        color = palette.muted,
                                        fontSize = 10.5.sp,
                                        fontFamily = FontFamily.Monospace,
                                    )
                                }
                                state.updateStatus.lastReceipt?.takeIf { it.message.isNotBlank() && (isOutdated || isAuth) }?.let { rec ->
                                    Text(
                                        "${rec.status.uppercase()}: ${rec.message}",
                                        color = if (rec.status == "verified") palette.success else palette.warning,
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.Medium,
                                    )
                                }
                            }
                        }

                        // Control Bar: OUTPUT MODE + VIDEO FILTER + PRIORITY
                        if (isDialogWide) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(14.dp),
                                verticalAlignment = Alignment.Bottom,
                            ) {
                                Column(modifier = Modifier.weight(1.45f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    SectionMicroLabel(strings.outputModeLabel, palette)
                                    SegmentedRow(
                                        options = listOf(
                                            OutputMode.MERGE to "${strings.modeMergeLabel} ($container)",
                                            OutputMode.AUDIO_ONLY to strings.modeAudioOnlyLabel,
                                            OutputMode.BOTH to strings.modeBothLabel,
                                            OutputMode.AUDIO_COPY to strings.modeAudioCopyLabel,
                                        ),
                                        selected = draft.outputMode,
                                        palette = palette,
                                        onSelect = { onIntent(DownloaderIntent.UpdateDraftOutputMode(it)) },
                                    )
                                }
                                if (showVideoColumn) {
                                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                        SectionMicroLabel(strings.videoFilterLabel, palette)
                                        SegmentedRow(
                                            options = listOf(
                                                VideoFilter.ALL to strings.filterAll,
                                                VideoFilter.WITH_SOUND to strings.filterWithSound,
                                                VideoFilter.VIDEO_ONLY to strings.filterVideoOnly,
                                            ),
                                            selected = draft.videoFilter,
                                            palette = palette,
                                            onSelect = { onIntent(DownloaderIntent.UpdateDraftVideoFilter(it)) },
                                        )
                                    }
                                }
                            }
                        } else {
                            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                                    SectionMicroLabel(strings.outputModeLabel, palette)
                                    SegmentedRow(
                                        options = listOf(
                                            OutputMode.MERGE to "${strings.modeMergeLabel} ($container)",
                                            OutputMode.AUDIO_ONLY to strings.modeAudioOnlyLabel,
                                            OutputMode.BOTH to strings.modeBothLabel,
                                            OutputMode.AUDIO_COPY to strings.modeAudioCopyLabel,
                                        ),
                                        selected = draft.outputMode,
                                        palette = palette,
                                        onSelect = { onIntent(DownloaderIntent.UpdateDraftOutputMode(it)) },
                                    )
                                }
                                if (showVideoColumn) {
                                    Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                                        SectionMicroLabel(strings.videoFilterLabel, palette)
                                        SegmentedRow(
                                            options = listOf(
                                                VideoFilter.ALL to strings.filterAll,
                                                VideoFilter.WITH_SOUND to strings.filterWithSound,
                                                VideoFilter.VIDEO_ONLY to strings.filterVideoOnly,
                                            ),
                                            selected = draft.videoFilter,
                                            palette = palette,
                                            onSelect = { onIntent(DownloaderIntent.UpdateDraftVideoFilter(it)) },
                                        )
                                    }
                                }
                            }
                        }

                        // Stream picker (or quick fallback presets if backend returned no stream list)
                        val hasStreams = media != null && (media.videos.isNotEmpty() || media.audios.isNotEmpty())
                        if (hasStreams) {
                            // Compatibility vs Max Quality toggle
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                SectionMicroLabel(strings.rankingLabel, palette)
                                Box(modifier = Modifier.widthIn(max = 360.dp)) {
                                    SegmentedRow(
                                        options = listOf(
                                            RankingProfile.COMPATIBILITY to strings.compatProfileLabel,
                                            RankingProfile.QUALITY to strings.qualityProfileLabel,
                                        ),
                                        selected = draft.rankingProfile,
                                        palette = palette,
                                        onSelect = { onIntent(DownloaderIntent.UpdateDraftProfile(it)) },
                                    )
                                }
                            }

                            if (isDialogWide && showVideoColumn) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.spacedBy(14.dp),
                                    verticalAlignment = Alignment.Top,
                                ) {
                                    VideoStreamColumn(
                                        videos = filteredVideos,
                                        selectedVideoId = draft.selectedVideoId,
                                        recommendedId = recommendedVideoId,
                                        strings = strings,
                                        palette = palette,
                                        useFa = useFa,
                                        onSelect = { onIntent(DownloaderIntent.SelectVideoFormat(it)) },
                                        modifier = Modifier.weight(1f),
                                    )
                                    AudioStreamColumn(
                                        audios = sortedAudios,
                                        selectedAudioId = draft.selectedAudioId,
                                        allowNone = showVideoColumn,
                                        strings = strings,
                                        palette = palette,
                                        useFa = useFa,
                                        onSelect = { onIntent(DownloaderIntent.SelectAudioFormat(it)) },
                                        modifier = Modifier.weight(1f),
                                    )
                                }
                            } else {
                                if (showVideoColumn) {
                                    VideoStreamColumn(
                                        videos = filteredVideos,
                                        selectedVideoId = draft.selectedVideoId,
                                        recommendedId = recommendedVideoId,
                                        strings = strings,
                                        palette = palette,
                                        useFa = useFa,
                                        onSelect = { onIntent(DownloaderIntent.SelectVideoFormat(it)) },
                                        modifier = Modifier.fillMaxWidth(),
                                    )
                                }
                                AudioStreamColumn(
                                    audios = sortedAudios,
                                    selectedAudioId = draft.selectedAudioId,
                                    allowNone = showVideoColumn,
                                    strings = strings,
                                    palette = palette,
                                    useFa = useFa,
                                    onSelect = { onIntent(DownloaderIntent.SelectAudioFormat(it)) },
                                    modifier = Modifier.fillMaxWidth(),
                                )
                            }
                        } else if (!draft.isFetching) {
                            Text(strings.quickPresetsHint, color = palette.muted, fontSize = 12.sp)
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
                                    RadioDot(selected = selected, palette = palette)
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
                        }

                        // Subtitles & post-processing pill bar
                        val availableSubLangs = buildList {
                            val seen = mutableSetOf<String>()
                            listOf("en", "fa").forEach { code ->
                                if (media == null || media.subtitles.any { it.lang == code } || code in selectedSubs) {
                                    if (seen.add(code)) add(code)
                                }
                            }
                            media?.subtitles.orEmpty().forEach { sub ->
                                if (sub.lang.isNotBlank() && seen.size < 8 && seen.add(sub.lang)) {
                                    add(sub.lang)
                                }
                            }
                        }
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(12.dp))
                                .background(palette.background)
                                .border(1.dp, palette.border, RoundedCornerShape(12.dp))
                                .padding(horizontal = 12.dp, vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            SectionMicroLabel(strings.subtitlesLabel, palette)
                            FlowRow(
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                                verticalArrangement = Arrangement.spacedBy(6.dp),
                                modifier = Modifier.weight(1f),
                            ) {
                                availableSubLangs.forEach { lang ->
                                    val on = draft.includeSubs && lang in selectedSubs
                                    ToggleChip(
                                        label = "${if (on) "✓ " else ""}${lang.uppercase()}",
                                        active = on,
                                        palette = palette,
                                        accentColor = palette.warning,
                                        onClick = { onIntent(DownloaderIntent.ToggleSubtitleLang(lang)) },
                                    )
                                }
                                ToggleChip(
                                    label = strings.dualSubs,
                                    active = draft.dualSubs,
                                    palette = palette,
                                    accentColor = palette.warning,
                                    onClick = { onIntent(DownloaderIntent.ToggleDraftDualSubs(!draft.dualSubs)) },
                                )
                                ToggleChip(
                                    label = strings.embedSubs,
                                    active = draft.embedSubs,
                                    palette = palette,
                                    accentColor = palette.warning,
                                    onClick = { onIntent(DownloaderIntent.ToggleDraftEmbedSubs(!draft.embedSubs)) },
                                )
                                ToggleChip(
                                    label = strings.chaptersChip,
                                    active = draft.embedChapters,
                                    palette = palette,
                                    accentColor = palette.warning,
                                    onClick = { onIntent(DownloaderIntent.ToggleDraftEmbedChapters(!draft.embedChapters)) },
                                )
                                ToggleChip(
                                    label = "UTF-8 BOM",
                                    active = draft.subBom,
                                    palette = palette,
                                    accentColor = palette.warning,
                                    onClick = { onIntent(DownloaderIntent.ToggleDraftSubBom(!draft.subBom)) },
                                )
                            }
                        }

                        // Compact 4-card summary strip
                        val speedValue = if (state.settings.speedLimitKbps <= 0) {
                            strings.fullSpeed
                        } else {
                            localizeDigits("${state.settings.speedLimitKbps / 1024.0} MB/s".replace(".0 ", " "), useFa)
                        }
                        val infoCards = listOf(
                            strings.saveToLabel to "~/Downloads",
                            strings.connectionsLabel to localizeDigits("${state.settings.maxConnections} segments", useFa),
                            strings.speedLimitShortLabel to speedValue,
                            strings.afterFinishLabel to (strings.postActionNames[state.settings.postAction] ?: "Notify"),
                        )
                        if (isDialogWide) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                infoCards.forEach { (k, v) ->
                                    DialogInfoCard(k, v, palette, Modifier.weight(1f))
                                }
                            }
                        } else {
                            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    DialogInfoCard(infoCards[0].first, infoCards[0].second, palette, Modifier.weight(1f))
                                    DialogInfoCard(infoCards[1].first, infoCards[1].second, palette, Modifier.weight(1f))
                                }
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    DialogInfoCard(infoCards[2].first, infoCards[2].second, palette, Modifier.weight(1f))
                                    DialogInfoCard(infoCards[3].first, infoCards[3].second, palette, Modifier.weight(1f))
                                }
                            }
                        }
                    }

                    HorizontalDivider(color = palette.border)

                    // Sticky Footer: Estimated size + Cancel + Queue Download
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(palette.surface)
                            .padding(horizontal = if (isDialogWide) 22.dp else 16.dp, vertical = 14.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                            ) {
                                Text(
                                    text = strings.estSizePrefix,
                                    color = palette.muted,
                                    fontSize = 12.5.sp,
                                )
                                Text(
                                    text = localizeDigits(estSize ?: "—", useFa),
                                    color = palette.foreground,
                                    fontSize = 13.5.sp,
                                    fontWeight = FontWeight.Bold,
                                    fontFamily = FontFamily.Monospace,
                                )
                                if (isDialogWide) {
                                    Text(
                                        text = "· $container · ${strings.readyToQueue}",
                                        color = palette.success,
                                        fontSize = 12.sp,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis,
                                    )
                                }
                            }
                        }
                        OutlinedButton(
                            onClick = { onIntent(DownloaderIntent.CloseAddDialog) },
                            shape = RoundedCornerShape(10.dp),
                        ) {
                            Text(strings.cancel, color = palette.foreground, fontSize = 13.sp)
                        }
                        Button(
                            onClick = { onIntent(DownloaderIntent.SubmitDraft) },
                            enabled = draft.url.isNotBlank(),
                            shape = RoundedCornerShape(10.dp),
                            colors = ButtonDefaults.buttonColors(
                                containerColor = palette.accent,
                                contentColor = palette.onAccent,
                            ),
                        ) {
                            Text("↓ ${strings.queueDownloadButton}", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun VideoStreamColumn(
    videos: List<VideoFormatOption>,
    selectedVideoId: String?,
    recommendedId: String?,
    strings: AppStrings,
    palette: DownloaderPalette,
    useFa: Boolean,
    onSelect: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(12.dp))
            .background(palette.background)
            .border(1.dp, palette.border, RoundedCornerShape(12.dp))
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            SectionMicroLabel(strings.videoStreams, palette)
            Text(
                localizeDigits("${videos.size}", useFa),
                color = palette.dim,
                fontSize = 11.sp,
            )
        }
        Column(
            modifier = Modifier.fillMaxWidth().heightIn(max = 220.dp).verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(7.dp),
        ) {
            videos.forEach { video ->
                val selected = video.formatId == selectedVideoId
                val details = buildList {
                    add(video.ext.uppercase())
                    add(video.displayCodec)
                    video.fps?.let { if (it > 30.0) add("${it.toInt()} fps") }
                    when {
                        video.hasDrm -> add("DRM")
                        video.isAv1 -> add(strings.av1CompatHint)
                        video.isHighCompat -> add(strings.bestCompatHint)
                        video.kind == "progressive" -> add(strings.filterWithSound)
                    }
                }.joinToString(" · ")
                val sizeLabel = formatBytes(video.filesize)
                    ?: video.tbrKbps?.let { "${it.toInt()} kbps" }
                    ?: ""

                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(if (selected) palette.accentSoft else palette.surface)
                        .border(
                            width = if (selected) 1.5.dp else 1.dp,
                            color = if (selected) palette.accent else palette.border,
                            shape = RoundedCornerShape(10.dp),
                        )
                        .clickable(enabled = !video.hasDrm) { onSelect(video.formatId) }
                        .padding(horizontal = 11.dp, vertical = 9.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    RadioDot(selected = selected, palette = palette)
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            Text(
                                text = localizeDigits(video.displayResolution, useFa),
                                color = if (video.hasDrm) palette.dim else palette.foreground,
                                fontSize = 13.sp,
                                fontWeight = FontWeight.Bold,
                            )
                            if (video.formatId == recommendedId) {
                                DialogPill(
                                    text = strings.recommendedBadge,
                                    bg = palette.successSoft,
                                    fg = palette.success,
                                )
                            }
                            if (video.isHdr) {
                                DialogPill(
                                    text = "HDR",
                                    bg = palette.warningSoft,
                                    fg = palette.warning,
                                )
                            }
                            if (video.isAv1) {
                                DialogPill(
                                    text = "AV1",
                                    bg = palette.warningSoft,
                                    fg = palette.warning,
                                )
                            }
                        }
                        Text(
                            text = localizeDigits(details, useFa),
                            color = palette.muted,
                            fontSize = 11.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                    if (sizeLabel.isNotBlank()) {
                        Text(
                            text = localizeDigits(sizeLabel, useFa),
                            color = if (selected) palette.accent else palette.muted,
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.SemiBold,
                            fontFamily = FontFamily.Monospace,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun AudioStreamColumn(
    audios: List<AudioFormatOption>,
    selectedAudioId: String?,
    allowNone: Boolean,
    strings: AppStrings,
    palette: DownloaderPalette,
    useFa: Boolean,
    onSelect: (String?) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(12.dp))
            .background(palette.background)
            .border(1.dp, palette.border, RoundedCornerShape(12.dp))
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            SectionMicroLabel(strings.audioStreams, palette)
            Text(
                localizeDigits("${audios.size}", useFa),
                color = palette.dim,
                fontSize = 11.sp,
            )
        }
        Column(
            modifier = Modifier.fillMaxWidth().heightIn(max = 220.dp).verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(7.dp),
        ) {
            audios.forEach { audio ->
                val selected = audio.formatId == selectedAudioId
                val details = buildList {
                    add(audio.displayCodec)
                    audio.abrKbps?.let { add("${it.toInt()} kbps") }
                    audio.sampleRateHz?.let { add("${(it / 1000.0).toString().removeSuffix(".0")} kHz") }
                    add(audio.ext.uppercase())
                }.joinToString(" · ")
                val sizeLabel = formatBytes(audio.filesize).orEmpty()

                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(if (selected) palette.accentSoft else palette.surface)
                        .border(
                            width = if (selected) 1.5.dp else 1.dp,
                            color = if (selected) palette.accent else palette.border,
                            shape = RoundedCornerShape(10.dp),
                        )
                        .clickable { onSelect(audio.formatId) }
                        .padding(horizontal = 11.dp, vertical = 9.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    RadioDot(selected = selected, palette = palette)
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            Text(
                                text = audio.displayTitle,
                                color = palette.foreground,
                                fontSize = 13.sp,
                                fontWeight = FontWeight.Bold,
                            )
                            if (audio.isOriginalAudio) {
                                DialogPill(
                                    text = strings.originalBadge,
                                    bg = palette.successSoft,
                                    fg = palette.success,
                                )
                            }
                            if (audio.isDrc) {
                                DialogPill(
                                    text = "DRC",
                                    bg = palette.warningSoft,
                                    fg = palette.warning,
                                )
                            }
                        }
                        Text(
                            text = localizeDigits(details, useFa),
                            color = palette.muted,
                            fontSize = 11.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                    if (sizeLabel.isNotBlank()) {
                        Text(
                            text = localizeDigits(sizeLabel, useFa),
                            color = if (selected) palette.accent else palette.muted,
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.SemiBold,
                            fontFamily = FontFamily.Monospace,
                        )
                    }
                }
            }
            if (allowNone) {
                val noneSelected = selectedAudioId == null
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(if (noneSelected) palette.accentSoft else palette.surface)
                        .border(
                            width = if (noneSelected) 1.5.dp else 1.dp,
                            color = if (noneSelected) palette.accent else palette.border,
                            shape = RoundedCornerShape(10.dp),
                        )
                        .clickable { onSelect(null) }
                        .padding(horizontal = 11.dp, vertical = 9.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    RadioDot(selected = noneSelected, palette = palette)
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(
                            strings.noneVideoOnlyTitle,
                            color = palette.foreground,
                            fontSize = 13.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                        Text(strings.noneVideoOnlySub, color = palette.muted, fontSize = 11.sp)
                    }
                    Text(
                        localizeDigits("0 MB", useFa),
                        color = palette.dim,
                        fontSize = 11.5.sp,
                        fontFamily = FontFamily.Monospace,
                    )
                }
            }
        }
    }
}

@Composable
private fun RadioDot(selected: Boolean, palette: DownloaderPalette) {
    Box(
        modifier = Modifier
            .size(16.dp)
            .clip(CircleShape)
            .border(
                width = if (selected) 5.dp else 1.5.dp,
                color = if (selected) palette.accent else palette.dim,
                shape = CircleShape,
            ),
    )
}

@Composable
private fun SectionMicroLabel(text: String, palette: DownloaderPalette) {
    Text(
        text = text,
        color = palette.dim,
        fontSize = 10.5.sp,
        fontWeight = FontWeight.Bold,
        letterSpacing = 0.6.sp,
    )
}

@Composable
private fun DialogPill(text: String, bg: Color, fg: Color) {
    Box(
        modifier = Modifier
            .clip(CircleShape)
            .background(bg)
            .padding(horizontal = 7.dp, vertical = 2.dp),
    ) {
        Text(text, color = fg, fontSize = 10.sp, fontWeight = FontWeight.SemiBold, maxLines = 1)
    }
}

@Composable
private fun ToggleChip(
    label: String,
    active: Boolean,
    palette: DownloaderPalette,
    accentColor: Color,
    onClick: () -> Unit,
) {
    Box(
        modifier = Modifier
            .clip(CircleShape)
            .background(if (active) accentColor.copy(alpha = 0.16f) else palette.surface)
            .border(1.dp, if (active) accentColor else palette.border, CircleShape)
            .clickable(onClick = onClick)
            .padding(horizontal = 10.dp, vertical = 5.dp),
    ) {
        Text(
            text = label,
            color = if (active) accentColor else palette.muted,
            fontSize = 11.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
        )
    }
}

@Composable
private fun DialogInfoCard(
    label: String,
    value: String,
    palette: DownloaderPalette,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(10.dp))
            .background(palette.background)
            .border(1.dp, palette.border, RoundedCornerShape(10.dp))
            .padding(horizontal = 11.dp, vertical = 9.dp),
        verticalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        SectionMicroLabel(label, palette)
        Text(
            text = value,
            color = palette.foreground,
            fontSize = 12.sp,
            fontWeight = FontWeight.SemiBold,
            fontFamily = FontFamily.Monospace,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
private fun ReportBugDialog(
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val preview = IssueReporter.buildBody(
        userNote = state.reportUserNote,
        errorDetails = state.reportErrorDetails,
        updateStatus = state.updateStatus,
    )
    AlertDialog(
        onDismissRequest = { onIntent(DownloaderIntent.OpenReportDialog(false)) },
        containerColor = palette.surface,
        shape = RoundedCornerShape(palette.dialogRadiusDp.dp),
        title = {
            Text(strings.reportBugLabel, color = palette.foreground, fontSize = 17.sp, fontWeight = FontWeight.Bold)
        },
        text = {
            Column(
                modifier = Modifier.fillMaxWidth().heightIn(max = 420.dp).verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Text(strings.reportBugSubtitle, color = palette.muted, fontSize = 12.sp)
                OutlinedTextField(
                    value = state.reportUserNote,
                    onValueChange = { onIntent(DownloaderIntent.UpdateReportNote(it)) },
                    label = { Text(strings.reportNoteLabel) },
                    minLines = 2,
                    textStyle = TextStyle(color = palette.foreground, fontSize = 14.sp),
                    shape = RoundedCornerShape(10.dp),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedTextColor = palette.foreground,
                        unfocusedTextColor = palette.foreground,
                        focusedBorderColor = palette.accent,
                        unfocusedBorderColor = palette.border,
                        focusedLabelColor = palette.accent,
                        unfocusedLabelColor = palette.muted,
                        cursorColor = palette.accent,
                        focusedContainerColor = palette.background,
                        unfocusedContainerColor = palette.background,
                    ),
                    modifier = Modifier.fillMaxWidth().heightIn(min = 72.dp),
                )
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(palette.background)
                        .border(1.dp, palette.border, RoundedCornerShape(10.dp))
                        .padding(10.dp),
                ) {
                    Text(
                        text = preview,
                        color = palette.muted,
                        fontSize = 11.sp,
                        fontFamily = FontFamily.Monospace,
                    )
                }
            }
        },
        dismissButton = {
            TextButton(onClick = { onIntent(DownloaderIntent.OpenReportDialog(false)) }) {
                Text(strings.cancel, color = palette.muted)
            }
        },
        confirmButton = {
            Button(
                onClick = {
                    val title = state.reportUserNote.ifBlank { "Bug report (Fetchly v${state.updateStatus.appVersion})" }
                    PlatformActions.openUrl(IssueReporter.buildIssueUrl(title, preview))
                    onIntent(DownloaderIntent.OpenReportDialog(false))
                },
                colors = ButtonDefaults.buttonColors(containerColor = palette.accent, contentColor = palette.onAccent),
            ) {
                Text(strings.openGitHubIssue, fontWeight = FontWeight.SemiBold)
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
    val useFa = state.settings.usePersianDigits
    val selectedItem = pl.items.firstOrNull { it.index == pl.selectedItemIndex }
    val shape = RoundedCornerShape(palette.dialogRadiusDp.dp)
    val closeOrBack: () -> Unit = {
        if (selectedItem != null) {
            onIntent(DownloaderIntent.SelectPlaylistItemDetail(null))
        } else {
            onIntent(DownloaderIntent.ClosePlaylistDialog)
        }
    }

    Dialog(
        onDismissRequest = closeOrBack,
        properties = DialogProperties(usePlatformDefaultWidth = false),
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth(0.94f)
                .widthIn(max = 720.dp)
                .heightIn(max = 740.dp)
                .border(1.dp, palette.border, shape),
            color = palette.surface,
            shape = shape,
        ) {
            Column(modifier = Modifier.fillMaxWidth()) {
                // Header
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 20.dp, vertical = 16.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    ThumbnailImage(
                        url = pl.thumbnailUrl ?: pl.items.firstOrNull()?.thumbnailUrl,
                        fallbackGlyph = "☰",
                        accentColor = palette.playlist,
                        bgColor = palette.playlistSoft,
                        modifier = Modifier
                            .size(width = 104.dp, height = 58.dp)
                            .clip(RoundedCornerShape(10.dp)),
                    )
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(
                            pl.title.ifBlank { strings.playlistTitle },
                            color = palette.foreground,
                            fontSize = 16.5.sp,
                            fontWeight = FontWeight.Bold,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                        )
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            DialogPill(
                                text = localizeDigits("${pl.selectedCount} / ${pl.items.size} ${strings.selectedSuffix}", useFa),
                                bg = palette.playlistSoft,
                                fg = palette.playlist,
                            )
                        }
                    }
                    Box(
                        modifier = Modifier
                            .size(32.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .background(palette.background)
                            .border(1.dp, palette.border, RoundedCornerShape(8.dp))
                            .clickable(onClick = closeOrBack),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text("✕", color = palette.muted, fontSize = 12.5.sp, fontWeight = FontWeight.Bold)
                    }
                }

                // Body
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f, fill = false)
                        .verticalScroll(rememberScrollState())
                        .padding(horizontal = 20.dp)
                        .padding(bottom = 14.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    if (pl.isLoading) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                            modifier = Modifier.padding(vertical = 18.dp),
                        ) {
                            CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = palette.playlist)
                            Text(strings.gettingButton, color = palette.muted, fontSize = 13.sp)
                        }
                    }
                    pl.error?.let {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(palette.dangerSoft)
                                .border(1.dp, palette.danger.copy(alpha = 0.4f), RoundedCornerShape(10.dp))
                                .padding(12.dp),
                        ) {
                            Text(it, color = palette.danger, fontSize = 12.5.sp)
                        }
                    }

                    if (pl.items.isNotEmpty() && selectedItem == null) {
                        // Batch controls: Select all + default quality + skip saved
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            TextButton(onClick = { onIntent(DownloaderIntent.TogglePlaylistSelectAll) }) {
                                Text(
                                    if (pl.selectedCount == pl.items.size) strings.filterAll + " ✓" else strings.filterAll,
                                    color = palette.accent,
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.SemiBold,
                                )
                            }
                            Box(modifier = Modifier.weight(1f).widthIn(max = 260.dp)) {
                                SegmentedRow(
                                    options = listOf(
                                        SimpleQualityPreset.FULL_HD to "1080p",
                                        SimpleQualityPreset.COMPACT_HD to "720p",
                                        SimpleQualityPreset.AUDIO_MP3 to "MP3",
                                    ),
                                    selected = pl.defaultPreset,
                                    palette = palette,
                                    onSelect = { onIntent(DownloaderIntent.SetPlaylistDefaultPreset(it)) },
                                )
                            }
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                modifier = Modifier.clickable { onIntent(DownloaderIntent.TogglePlaylistSkipArchived) },
                            ) {
                                Checkbox(checked = pl.skipArchived, onCheckedChange = { onIntent(DownloaderIntent.TogglePlaylistSkipArchived) })
                                Text(strings.skipSaved, color = palette.muted, fontSize = 11.5.sp)
                            }
                        }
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
                                        .size(width = 76.dp, height = 43.dp)
                                        .clip(RoundedCornerShape(7.dp)),
                                )
                                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                                    ) {
                                        Text(
                                            item.title.ifBlank { item.url },
                                            color = if (item.isArchived) palette.muted else palette.foreground,
                                            fontSize = 13.sp,
                                            fontWeight = FontWeight.Medium,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis,
                                            modifier = Modifier.weight(1f, fill = false),
                                        )
                                        if (item.isArchived) {
                                            DialogPill(
                                                text = strings.alreadySaved,
                                                bg = palette.successSoft,
                                                fg = palette.success,
                                            )
                                        }
                                    }
                                    val meta = buildList {
                                        add(strings.presetTitles[item.preset] ?: item.preset.name)
                                        item.formattedDuration?.let { add(localizeDigits(it, useFa)) }
                                    }.joinToString(" · ")
                                    Text(
                                        meta,
                                        color = if (item.isCustomOverride) palette.accent else palette.muted,
                                        fontSize = 11.sp,
                                    )
                                }
                                Text(strings.customize, color = palette.accent, fontSize = 11.5.sp, fontWeight = FontWeight.SemiBold)
                            }
                        }
                    }
                }

                HorizontalDivider(color = palette.border)

                // Footer
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(palette.surface)
                        .padding(horizontal = 20.dp, vertical = 14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Spacer(Modifier.weight(1f))
                    OutlinedButton(
                        onClick = closeOrBack,
                        shape = RoundedCornerShape(10.dp),
                    ) {
                        Text(strings.cancel, color = palette.foreground, fontSize = 13.sp)
                    }
                    if (selectedItem != null) {
                        Button(
                            onClick = { onIntent(DownloaderIntent.SelectPlaylistItemDetail(null)) },
                            shape = RoundedCornerShape(10.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = palette.accent, contentColor = palette.onAccent),
                        ) {
                            Text(strings.done, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                        }
                    } else {
                        Button(
                            onClick = { onIntent(DownloaderIntent.SubmitPlaylist) },
                            enabled = pl.selectedCount > 0,
                            shape = RoundedCornerShape(10.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = palette.accent, contentColor = palette.onAccent),
                        ) {
                            Text(
                                localizeDigits("↓ ${strings.downloadButton} (${pl.selectedCount})", useFa),
                                fontSize = 13.sp,
                                fontWeight = FontWeight.SemiBold,
                            )
                        }
                    }
                }
            }
        }
    }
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
    showTraySettings: Boolean = false,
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
                val fieldColors = OutlinedTextFieldDefaults.colors(
                    focusedTextColor = palette.foreground,
                    unfocusedTextColor = palette.foreground,
                    focusedBorderColor = palette.accent,
                    unfocusedBorderColor = palette.border,
                    focusedLabelColor = palette.accent,
                    unfocusedLabelColor = palette.muted,
                    cursorColor = palette.accent,
                    focusedContainerColor = palette.background,
                    unfocusedContainerColor = palette.background,
                )
                OutlinedTextField(
                    value = settings.speedLimitKbps.toString(),
                    onValueChange = { onIntent(DownloaderIntent.SetSpeedLimitKbps(it.toIntOrNull() ?: 0)) },
                    label = { Text(strings.speedLimitLabel) },
                    singleLine = true,
                    textStyle = TextStyle(color = palette.foreground, fontSize = 14.sp),
                    shape = RoundedCornerShape(10.dp),
                    colors = fieldColors,
                    modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(strings.autoRetryLabel, color = palette.foreground, fontSize = 13.sp, modifier = Modifier.weight(1f))
                    Switch(checked = settings.autoRetry, onCheckedChange = { onIntent(DownloaderIntent.ToggleAutoRetry(it)) })
                }
                if (showTraySettings) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween,
                    ) {
                        Text(strings.showTrayIconLabel, color = palette.foreground, fontSize = 13.sp, modifier = Modifier.weight(1f))
                        Switch(checked = settings.showTrayIcon, onCheckedChange = { onIntent(DownloaderIntent.ToggleShowTrayIcon(it)) })
                    }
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
                    textStyle = TextStyle(color = palette.foreground, fontSize = 14.sp),
                    shape = RoundedCornerShape(10.dp),
                    colors = fieldColors,
                    modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
                )
                if (settings.daemonEndpoint != "unix") {
                    OutlinedTextField(
                        value = settings.daemonEndpoint,
                        onValueChange = { onIntent(DownloaderIntent.SetDaemonEndpoint(it)) },
                        label = { Text("Daemon address (host:port, restart after change)") },
                        singleLine = true,
                        textStyle = TextStyle(color = palette.foreground, fontSize = 14.sp),
                        shape = RoundedCornerShape(10.dp),
                        colors = fieldColors,
                        modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
                    )
                }

                HorizontalDivider(color = palette.border)
                Text(strings.updatesSection, color = palette.accent, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                val up = state.updateStatus
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(11.dp))
                        .background(palette.background)
                        .border(1.dp, palette.border, RoundedCornerShape(11.dp))
                        .padding(11.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(strings.appUpdateTitle, color = palette.foreground, fontSize = 12.5.sp, fontWeight = FontWeight.SemiBold)
                            Text(
                                buildString {
                                    append("v${up.appVersion}")
                                    if (up.appUpdateAvailable && up.appLatest != null) append(" → v${up.appLatest}")
                                    else if (up.checkedAt != null) append(" · ${strings.upToDateLabel}")
                                },
                                color = if (up.appUpdateAvailable) palette.accent else palette.muted,
                                fontSize = 11.sp,
                                fontFamily = FontFamily.Monospace,
                            )
                        }
                        when {
                            state.appUpdateProgress.restartRequired -> Button(
                                onClick = { onIntent(DownloaderIntent.RestartApp) },
                                shape = RoundedCornerShape(8.dp),
                            ) {
                                Text(strings.restartNowButton, fontSize = 11.sp)
                            }
                            state.appUpdateProgress.isActive -> OutlinedButton(
                                onClick = { onIntent(DownloaderIntent.CancelAppUpdate) },
                                shape = RoundedCornerShape(8.dp),
                            ) {
                                Text(strings.cancelUpdateButton, color = palette.foreground, fontSize = 11.sp)
                            }
                            up.appUpdateAvailable -> OutlinedButton(
                                onClick = { onIntent(DownloaderIntent.StartAppUpdate) },
                                shape = RoundedCornerShape(8.dp),
                            ) {
                                Text(strings.downloadUpdateButton, color = palette.accent, fontSize = 11.sp)
                            }
                        }
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(strings.engineUpdateTitle, color = palette.foreground, fontSize = 12.5.sp, fontWeight = FontWeight.SemiBold)
                            Text(
                                buildString {
                                    append(up.engineVersion ?: "—")
                                    if (up.engineUpdateAvailable && up.engineLatest != null) append(" → ${up.engineLatest}")
                                    else if (up.checkedAt != null && up.engineVersion != null) append(" · ${strings.upToDateLabel}")
                                },
                                color = if (up.engineUpdateAvailable) palette.warning else palette.muted,
                                fontSize = 11.sp,
                                fontFamily = FontFamily.Monospace,
                            )
                        }
                        Button(
                            onClick = { onIntent(DownloaderIntent.UpdateEngine) },
                            enabled = !state.isUpdatingEngine,
                            shape = RoundedCornerShape(8.dp),
                            colors = ButtonDefaults.buttonColors(
                                containerColor = palette.accentSoft,
                                contentColor = palette.accent,
                            ),
                        ) {
                            Text(
                                if (state.isUpdatingEngine) strings.updatingEngineLabel else strings.updateEngineButton,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.SemiBold,
                            )
                        }
                    }
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        OutlinedButton(
                            onClick = { onIntent(DownloaderIntent.OpenUpdatesDialog(true)) },
                            enabled = !state.isCheckingUpdates && !state.isUpdatingEngine,
                            shape = RoundedCornerShape(8.dp),
                        ) {
                            Text(
                                strings.updatesNavLabel,
                                color = palette.foreground,
                                fontSize = 11.sp,
                            )
                        }
                        OutlinedButton(
                            onClick = { onIntent(DownloaderIntent.CheckUpdates) },
                            enabled = !state.isCheckingUpdates,
                            shape = RoundedCornerShape(8.dp),
                        ) {
                            Text(
                                if (state.isCheckingUpdates) strings.checkingUpdatesLabel else strings.checkUpdatesButton,
                                color = palette.foreground,
                                fontSize = 11.sp,
                            )
                        }
                    }
                    up.lastReceipt?.takeIf { it.message.isNotBlank() }?.let { rec ->
                        Text(
                            "${rec.status.uppercase()}: ${rec.message}",
                            color = if (rec.status == "verified") palette.success else palette.warning,
                            fontSize = 10.5.sp,
                        )
                    }
                    Text(
                        "${strings.signedPacksLabel}: ${up.packVerification.uppercase()} · keyring: ${up.keyringBackend} · ${up.installedPacksCount} installed",
                        color = palette.dim,
                        fontSize = 10.5.sp,
                        fontFamily = FontFamily.Monospace,
                    )
                }

                Text(strings.browserCookiesLabel, color = palette.foreground, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                Text(strings.browserCookiesHint, color = palette.muted, fontSize = 11.sp)
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    listOf("" to strings.browserCookiesNone, "chrome" to "Chrome", "firefox" to "Firefox", "chromium" to "Chromium", "brave" to "Brave", "edge" to "Edge").forEach { (id, label) ->
                        val active = up.cookiesFromBrowser == id
                        ToggleChip(
                            label = if (active && id.isNotEmpty()) "✓ $label" else label,
                            active = active,
                            palette = palette,
                            accentColor = palette.accent,
                            onClick = { onIntent(DownloaderIntent.SetBrowserCookies(id)) },
                        )
                    }
                }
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

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun UpdatesDialog(
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val prefs = state.updatePrefs
    val status = state.updateStatus
    val useFa = state.settings.usePersianDigits
    val busy = state.isCheckingUpdates || state.isUpdatingEngine
    val shape = RoundedCornerShape(palette.dialogRadiusDp.dp)

    Dialog(
        onDismissRequest = { onIntent(DownloaderIntent.OpenUpdatesDialog(false)) },
        properties = DialogProperties(usePlatformDefaultWidth = false),
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth(0.94f)
                .widthIn(max = 600.dp)
                .heightIn(max = 700.dp)
                .border(1.dp, palette.border, shape),
            color = palette.surface,
            shape = shape,
        ) {
            Column(modifier = Modifier.fillMaxWidth()) {
                // Header (matches Fetchly Smart Fetch Dialog language)
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 22.dp, vertical = 18.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Box(
                        modifier = Modifier
                            .size(38.dp)
                            .clip(RoundedCornerShape(11.dp))
                            .background(palette.accentSoft),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text("↻", color = palette.accent, fontSize = 19.sp, fontWeight = FontWeight.Bold)
                    }
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(
                            text = strings.updatesSection,
                            color = palette.foreground,
                            fontSize = 17.sp,
                            fontWeight = FontWeight.Bold,
                        )
                        Text(
                            text = strings.updatesSubtitle,
                            color = palette.muted,
                            fontSize = 12.sp,
                        )
                    }
                    Box(
                        modifier = Modifier
                            .size(32.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .background(palette.background)
                            .border(1.dp, palette.border, RoundedCornerShape(8.dp))
                            .clickable { onIntent(DownloaderIntent.OpenUpdatesDialog(false)) },
                        contentAlignment = Alignment.Center,
                    ) {
                        Text("✕", color = palette.muted, fontSize = 12.5.sp, fontWeight = FontWeight.Bold)
                    }
                }

                // Scrollable Fetchly component cards
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f, fill = false)
                        .verticalScroll(rememberScrollState())
                        .padding(horizontal = 22.dp)
                        .padding(bottom = 18.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    // Fetchly App Card (in-app resumable download + SHA-256 + atomic swap)
                    val appProg = state.appUpdateProgress
                    val appCardStatus = when {
                        appProg.isActive && appProg.totalBytes != null && appProg.totalBytes > 0L && appProg.phase == "downloading" -> {
                            val done = formatBytes(appProg.downloadedBytes) ?: "0 B"
                            val tot = formatBytes(appProg.totalBytes) ?: "?"
                            val speedText = if (appProg.speedBps > 0) " · ${formatBytes(appProg.speedBps.toLong()) ?: "0 B"}/s" else ""
                            localizeDigits("${appProg.message} ($done / $tot$speedText)", useFa)
                        }
                        appProg.phase != "idle" && appProg.message.isNotBlank() -> appProg.message
                        status.appStatusText.isNotBlank() -> status.appStatusText
                        status.appUpdateAvailable && status.appLatest != null ->
                            "Fetchly v${status.appLatest} is ready to download and install in-app."
                        else -> "Checks VahidGarousi/Fetchly GitHub Releases."
                    }
                    FetchlyUpdateCard(
                        glyph = "↓",
                        glyphBg = palette.accentSoft,
                        glyphTint = palette.accent,
                        title = strings.appUpdateTitle,
                        versionPill = localizeDigits("v${status.appVersion}", useFa),
                        badgeText = when {
                            !prefs.checkApp -> strings.skippedLabel
                            appProg.restartRequired -> strings.restartNowButton
                            appProg.isActive -> appProg.phase.replaceFirstChar { it.uppercase() }
                            appProg.phase == "failed" -> "Failed"
                            status.appUpdateAvailable && status.appLatest != null ->
                                "${strings.updateReadyBadge} · v${status.appLatest}"
                            status.checkedAt != null -> strings.upToDateLabel
                            else -> null
                        },
                        badgeBg = when {
                            appProg.phase == "failed" -> palette.dangerSoft
                            appProg.restartRequired -> palette.successSoft
                            status.appUpdateAvailable || appProg.isActive -> palette.accentSoft
                            else -> palette.successSoft
                        },
                        badgeFg = when {
                            !prefs.checkApp -> palette.dim
                            appProg.phase == "failed" -> palette.danger
                            appProg.restartRequired -> palette.success
                            status.appUpdateAvailable || appProg.isActive -> palette.accent
                            else -> palette.success
                        },
                        enabled = prefs.checkApp,
                        onToggleEnabled = { onIntent(DownloaderIntent.SetUpdatePrefs(prefs.copy(checkApp = it))) },
                        statusText = appCardStatus,
                        isLoading = (state.isCheckingUpdates && prefs.checkApp) || appProg.isActive,
                        progressFraction = if (appProg.isActive && appProg.phase == "downloading") appProg.fraction else null,
                        showPreRelease = true,
                        preRelease = prefs.appPrerelease,
                        onTogglePreRelease = {
                            onIntent(DownloaderIntent.SetUpdatePrefs(prefs.copy(appPrerelease = it)))
                        },
                        metaHint = "In-app · SHA-256 · Rollback safe",
                        actionLabel = when {
                            appProg.restartRequired -> strings.restartNowButton
                            appProg.isActive -> strings.cancelUpdateButton
                            status.appUpdateAvailable || appProg.phase == "failed" -> strings.downloadUpdateButton
                            else -> null
                        },
                        onAction = {
                            when {
                                appProg.restartRequired -> onIntent(DownloaderIntent.RestartApp)
                                appProg.isActive -> onIntent(DownloaderIntent.CancelAppUpdate)
                                else -> onIntent(DownloaderIntent.StartAppUpdate)
                            }
                        },
                        strings = strings,
                        palette = palette,
                    )

                    // yt-dlp Engine Card
                    FetchlyUpdateCard(
                        glyph = "⚙",
                        glyphBg = palette.warningSoft,
                        glyphTint = palette.warning,
                        title = strings.engineUpdateTitle,
                        versionPill = localizeDigits(status.engineVersion ?: "—", useFa),
                        badgeText = when {
                            !prefs.checkEngine -> strings.skippedLabel
                            state.isUpdatingEngine -> strings.updatingEngineLabel
                            status.engineUpdateAvailable && status.engineLatest != null ->
                                "${strings.updateReadyBadge} · ${status.engineLatest}"
                            status.checkedAt != null && status.engineVersion != null -> strings.upToDateLabel
                            else -> null
                        },
                        badgeBg = if (status.engineUpdateAvailable || state.isUpdatingEngine) {
                            palette.warningSoft
                        } else {
                            palette.successSoft
                        },
                        badgeFg = when {
                            !prefs.checkEngine -> palette.dim
                            status.engineUpdateAvailable || state.isUpdatingEngine -> palette.warning
                            else -> palette.success
                        },
                        enabled = prefs.checkEngine,
                        onToggleEnabled = { onIntent(DownloaderIntent.SetUpdatePrefs(prefs.copy(checkEngine = it))) },
                        statusText = when {
                            state.isUpdatingEngine -> "Downloading & verifying SHA-256 from GitHub Releases…"
                            status.engineStatusText.isNotBlank() -> status.engineStatusText
                            else -> "Checks yt-dlp/yt-dlp GitHub Releases with SHA-256 verification."
                        },
                        isLoading = (state.isCheckingUpdates || state.isUpdatingEngine) && prefs.checkEngine,
                        showPreRelease = true,
                        preRelease = prefs.enginePrerelease,
                        onTogglePreRelease = {
                            onIntent(DownloaderIntent.SetUpdatePrefs(prefs.copy(enginePrerelease = it)))
                        },
                        metaHint = "SHA-256 verified",
                        actionLabel = null,
                        onAction = {},
                        strings = strings,
                        palette = palette,
                    )

                    // Signed Engine Packs Card
                    FetchlyUpdateCard(
                        glyph = "✓",
                        glyphBg = palette.successSoft,
                        glyphTint = palette.success,
                        title = strings.signedPacksLabel,
                        versionPill = status.packVerification.uppercase(),
                        badgeText = localizeDigits("${status.installedPacksCount} installed", useFa),
                        badgeBg = palette.surfaceElevated,
                        badgeFg = palette.muted,
                        enabled = prefs.checkPacks,
                        onToggleEnabled = { onIntent(DownloaderIntent.SetUpdatePrefs(prefs.copy(checkPacks = it))) },
                        statusText = status.packsStatusText.ifBlank {
                            "Verified before install · OS keyring: ${status.keyringBackend}"
                        },
                        isLoading = false,
                        showPreRelease = false,
                        preRelease = false,
                        onTogglePreRelease = {},
                        metaHint = "Keyring: ${status.keyringBackend}",
                        actionLabel = null,
                        onAction = {},
                        strings = strings,
                        palette = palette,
                    )

                    if (state.mediaEnv.components.isNotEmpty()) {
                        Spacer(Modifier.height(4.dp))
                        SectionMicroLabel(strings.codecsSection, palette)
                        state.mediaEnv.components.forEach { comp ->
                            val isInstallingThis = state.isInstallingCodec && state.installingCodecId == comp.id
                            val compReceipt = status.lastReceipt?.takeIf { it.target == "system:${comp.id}" }
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(palette.cornerRadiusDp.dp))
                                    .background(palette.background)
                                    .border(1.dp, if (isInstallingThis) palette.accent else palette.border, RoundedCornerShape(palette.cornerRadiusDp.dp))
                                    .padding(horizontal = 13.dp, vertical = 10.dp),
                                verticalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                                ) {
                                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                        Row(
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                                        ) {
                                            Text(comp.label, color = palette.foreground, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                                            DialogPill(
                                                text = when {
                                                    isInstallingThis -> "Installing…"
                                                    comp.installed -> strings.installedBadge
                                                    else -> strings.missingBadge
                                                },
                                                bg = when {
                                                    isInstallingThis -> palette.accentSoft
                                                    comp.installed -> palette.successSoft
                                                    else -> palette.warningSoft
                                                },
                                                fg = when {
                                                    isInstallingThis -> palette.accent
                                                    comp.installed -> palette.success
                                                    else -> palette.warning
                                                },
                                            )
                                        }
                                        val detailText = when {
                                            isInstallingThis -> "Running: ${comp.installCommand.ifBlank { comp.packageName }}…"
                                            compReceipt != null && compReceipt.message.isNotBlank() && !comp.installed -> compReceipt.message
                                            else -> comp.reason
                                        }
                                        val detailColor = when {
                                            isInstallingThis -> palette.accent
                                            compReceipt != null && compReceipt.status == "failed" && !comp.installed -> palette.danger
                                            else -> palette.muted
                                        }
                                        Text(detailText, color = detailColor, fontSize = 11.5.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                                    }
                                    if (comp.canInstall) {
                                        OutlinedButton(
                                            onClick = { onIntent(DownloaderIntent.RequestCodecInstall(comp)) },
                                            enabled = !state.isInstallingCodec,
                                            shape = RoundedCornerShape(8.dp),
                                        ) {
                                            if (isInstallingThis) {
                                                CircularProgressIndicator(
                                                    modifier = Modifier.size(12.dp),
                                                    strokeWidth = 2.dp,
                                                    color = palette.accent,
                                                )
                                                Spacer(Modifier.width(6.dp))
                                                Text("Installing…", color = palette.accent, fontSize = 11.5.sp, fontWeight = FontWeight.SemiBold)
                                            } else {
                                                Text(strings.installButton, color = palette.accent, fontSize = 11.5.sp, fontWeight = FontWeight.SemiBold)
                                            }
                                        }
                                    }
                                }
                                if (isInstallingThis) {
                                    LinearProgressIndicator(
                                        modifier = Modifier.fillMaxWidth().height(3.dp).clip(CircleShape),
                                        color = palette.accent,
                                        trackColor = palette.track,
                                    )
                                }
                            }
                        }
                    }
                }

                HorizontalDivider(color = palette.border)

                // Clean Fetchly footer: Use proxy chip + Check only + Update now
                FlowRow(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(palette.surface)
                        .padding(horizontal = 22.dp, vertical = 14.dp),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                    itemVerticalAlignment = Alignment.CenterVertically,
                ) {
                    ToggleChip(
                        label = "${if (prefs.useProxy) "● " else "○ "}${strings.updateViaProxy}",
                        active = prefs.useProxy,
                        palette = palette,
                        accentColor = palette.success,
                        onClick = { onIntent(DownloaderIntent.SetUpdatePrefs(prefs.copy(useProxy = !prefs.useProxy))) },
                    )
                    Spacer(Modifier.weight(1f))
                    val allUpToDate = status.checkedAt != null && !status.hasAnyUpdate && !state.isUpdatingEngine && !state.appUpdateProgress.isActive && !state.appUpdateProgress.restartRequired
                    if (allUpToDate) {
                        OutlinedButton(
                            onClick = { onIntent(DownloaderIntent.RunUpdates(install = false)) },
                            enabled = !busy,
                            shape = RoundedCornerShape(10.dp),
                        ) {
                            Text(
                                if (state.isCheckingUpdates) strings.checkingUpdatesLabel else strings.onlyCheckButton,
                                color = palette.foreground,
                                fontSize = 13.sp,
                            )
                        }
                    } else {
                        OutlinedButton(
                            onClick = { onIntent(DownloaderIntent.RunUpdates(install = false)) },
                            enabled = !busy,
                            shape = RoundedCornerShape(10.dp),
                        ) {
                            Text(
                                if (state.isCheckingUpdates) strings.checkingUpdatesLabel else strings.onlyCheckButton,
                                color = palette.foreground,
                                fontSize = 13.sp,
                            )
                        }
                        if (state.appUpdateProgress.restartRequired) {
                            Button(
                                onClick = { onIntent(DownloaderIntent.RestartApp) },
                                shape = RoundedCornerShape(10.dp),
                                colors = ButtonDefaults.buttonColors(
                                    containerColor = palette.accent,
                                    contentColor = palette.onAccent,
                                ),
                            ) {
                                Text(strings.restartNowButton, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                            }
                        } else {
                            Button(
                                onClick = { onIntent(DownloaderIntent.RunUpdates(install = true)) },
                                enabled = !busy,
                                shape = RoundedCornerShape(10.dp),
                                colors = ButtonDefaults.buttonColors(
                                    containerColor = palette.accent,
                                    contentColor = palette.onAccent,
                                ),
                            ) {
                                if (state.isUpdatingEngine) {
                                    CircularProgressIndicator(
                                        modifier = Modifier.size(14.dp),
                                        strokeWidth = 2.dp,
                                        color = palette.onAccent,
                                    )
                                    Spacer(Modifier.width(6.dp))
                                    Text(strings.updatingEngineLabel, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                                } else {
                                    Text("↓ ${strings.checkAndUpdateButton}", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun FetchlyUpdateCard(
    glyph: String,
    glyphBg: Color,
    glyphTint: Color,
    title: String,
    versionPill: String,
    badgeText: String?,
    badgeBg: Color,
    badgeFg: Color,
    enabled: Boolean,
    onToggleEnabled: (Boolean) -> Unit,
    statusText: String,
    isLoading: Boolean,
    progressFraction: Float? = null,
    showPreRelease: Boolean,
    preRelease: Boolean,
    onTogglePreRelease: (Boolean) -> Unit,
    metaHint: String,
    actionLabel: String?,
    onAction: () -> Unit,
    strings: AppStrings,
    palette: DownloaderPalette,
) {
    val cardShape = RoundedCornerShape(palette.cornerRadiusDp.dp)
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(cardShape)
            .background(palette.background)
            .border(
                width = 1.dp,
                color = if (enabled) palette.border else palette.border.copy(alpha = 0.5f),
                shape = cardShape,
            )
            .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        // Card header row
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(34.dp)
                    .clip(RoundedCornerShape(9.dp))
                    .background(if (enabled) glyphBg else palette.surfaceElevated),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    glyph,
                    color = if (enabled) glyphTint else palette.dim,
                    fontSize = 15.sp,
                    fontWeight = FontWeight.Bold,
                )
            }
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Text(
                        text = title,
                        color = if (enabled) palette.foreground else palette.muted,
                        fontSize = 14.sp,
                        fontWeight = FontWeight.Bold,
                    )
                    DialogPill(text = versionPill, bg = palette.surfaceElevated, fg = palette.muted)
                    if (badgeText != null) {
                        DialogPill(text = badgeText, bg = badgeBg, fg = badgeFg)
                    }
                }
                Text(
                    text = statusText,
                    color = if (enabled) palette.muted else palette.dim,
                    fontSize = 12.sp,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            Switch(checked = enabled, onCheckedChange = onToggleEnabled)
        }

        if (isLoading) {
            if (progressFraction != null) {
                LinearProgressIndicator(
                    progress = { progressFraction },
                    modifier = Modifier.fillMaxWidth().height(4.dp).clip(CircleShape),
                    color = palette.accent,
                    trackColor = palette.track,
                )
            } else {
                LinearProgressIndicator(
                    modifier = Modifier.fillMaxWidth().height(3.dp).clip(CircleShape),
                    color = palette.accent,
                    trackColor = palette.track,
                )
            }
        }

        // Card footer: subtle pre-release chip + hint + optional Download button
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            if (showPreRelease) {
                ToggleChip(
                    label = "${if (preRelease) "✓ " else ""}${strings.checkPreRelease}",
                    active = preRelease,
                    palette = palette,
                    accentColor = palette.accent,
                    onClick = { onTogglePreRelease(!preRelease) },
                )
            }
            Text(
                text = metaHint,
                color = palette.dim,
                fontSize = 11.sp,
                fontFamily = FontFamily.Monospace,
                modifier = Modifier.weight(1f),
            )
            if (actionLabel != null) {
                Button(
                    onClick = onAction,
                    shape = RoundedCornerShape(8.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = palette.accentSoft,
                        contentColor = palette.accent,
                    ),
                ) {
                    Text(actionLabel, fontSize = 11.5.sp, fontWeight = FontWeight.SemiBold)
                }
            }
        }
    }
}

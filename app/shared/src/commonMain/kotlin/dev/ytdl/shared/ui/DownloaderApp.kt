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
import androidx.compose.foundation.layout.PaddingValues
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
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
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
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import dev.ytdl.shared.i18n.AppStrings
import dev.ytdl.shared.i18n.localizeDigits
import dev.ytdl.shared.i18n.stringsFor
import dev.ytdl.shared.model.AppLanguage
import dev.ytdl.shared.model.AudioFormatOption
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.OutputMode
import dev.ytdl.shared.model.PostAction
import dev.ytdl.shared.model.RankingProfile
import dev.ytdl.shared.model.ResolvedMedia
import dev.ytdl.shared.model.VideoFilter
import dev.ytdl.shared.model.VideoFormatOption
import dev.ytdl.shared.mvi.DownloaderIntent
import dev.ytdl.shared.mvi.DownloaderState
import dev.ytdl.shared.theme.DownloaderPalette
import dev.ytdl.shared.theme.DownloaderTheme

@Composable
fun DownloaderApp(
    state: DownloaderState,
    onIntent: (DownloaderIntent) -> Unit,
    palette: DownloaderPalette = DownloaderPalette(),
    systemLanguageCode: String = "en",
) {
    val strings = stringsFor(state.settings.language, systemLanguageCode)
    val direction = if (strings.isRtl) LayoutDirection.Rtl else LayoutDirection.Ltr

    DownloaderTheme(palette = palette) {
        CompositionLocalProvider(LocalLayoutDirection provides direction) {
            Surface(
                modifier = Modifier.fillMaxSize(),
                color = palette.background,
            ) {
                BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
                    val isWide = maxWidth >= 760.dp
                    if (isWide) {
                        Row(modifier = Modifier.fillMaxSize()) {
                            Sidebar(
                                state = state,
                                strings = strings,
                                palette = palette,
                                onIntent = onIntent,
                            )
                            Box(
                                modifier = Modifier
                                    .width(1.dp)
                                    .fillMaxHeight()
                                    .background(palette.border),
                            )
                            MainWorkspace(
                                state = state,
                                strings = strings,
                                palette = palette,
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
                                palette = palette,
                                onIntent = onIntent,
                            )
                            MainWorkspace(
                                state = state,
                                strings = strings,
                                palette = palette,
                                isWide = false,
                                onIntent = onIntent,
                                modifier = Modifier.weight(1f).fillMaxWidth(),
                            )
                        }
                    }
                }
            }

            if (state.settingsOpen) {
                SettingsDialog(
                    state = state,
                    strings = strings,
                    palette = palette,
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
    val shape = RoundedCornerShape(8.dp)

    Column(
        modifier = Modifier
            .width(224.dp)
            .fillMaxHeight()
            .background(palette.surface)
            .padding(horizontal = 14.dp, vertical = 18.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        // Brand Header
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 6.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(30.dp)
                    .clip(RoundedCornerShape(8.dp))
                    .background(palette.accent),
                contentAlignment = Alignment.Center,
            ) {
                Text("↓", color = palette.onAccent, fontWeight = FontWeight.Bold, fontSize = 16.sp)
            }
            Column {
                Text(
                    text = strings.appTitle,
                    style = MaterialTheme.typography.titleMedium,
                    color = palette.foreground,
                    fontWeight = FontWeight.Bold,
                )
                Text(
                    text = if (state.daemonConnected) strings.daemonConnected else "Offline",
                    style = MaterialTheme.typography.labelSmall,
                    color = if (state.daemonConnected) palette.success else palette.warning,
                )
            }
        }

        Spacer(Modifier.height(10.dp))

        DownloadCategory.entries.forEach { category ->
            val isSelected = category == state.selectedCategory
            val count = if (category == DownloadCategory.ALL) {
                state.jobs.size
            } else {
                state.jobs.count { it.category == category }
            }
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(shape)
                    .background(if (isSelected) palette.accent.copy(alpha = 0.14f) else Color.Transparent)
                    .clickable { onIntent(DownloaderIntent.SelectCategory(category)) }
                    .padding(horizontal = 10.dp, vertical = 9.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(9.dp),
                ) {
                    Box(
                        modifier = Modifier
                            .size(7.dp)
                            .clip(CircleShape)
                            .background(if (isSelected) palette.accent else categoryColor(category, palette).copy(alpha = 0.65f)),
                    )
                    Text(
                        text = strings.categoryNames[category] ?: category.wireName,
                        style = MaterialTheme.typography.bodyMedium,
                        color = if (isSelected) palette.accent else palette.foreground,
                        fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                    )
                }
                if (count > 0) {
                    Text(
                        text = localizeDigits(count.toString(), useFa),
                        style = MaterialTheme.typography.labelSmall,
                        color = if (isSelected) palette.accent else palette.muted,
                    )
                }
            }
        }

        Spacer(Modifier.weight(1f))
        HorizontalDivider(color = palette.border)
        Spacer(Modifier.height(8.dp))

        // Quick language toggle pill
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(shape)
                .background(palette.elevated)
                .border(1.dp, palette.border, shape)
                .padding(3.dp),
            horizontalArrangement = Arrangement.spacedBy(2.dp),
        ) {
            listOf(AppLanguage.EN to "EN", AppLanguage.FA to "فارسی").forEach { (lang, label) ->
                val active = state.settings.language == lang ||
                    (state.settings.language == AppLanguage.SYSTEM && lang == AppLanguage.EN)
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .clip(RoundedCornerShape(6.dp))
                        .background(if (active) palette.accent else Color.Transparent)
                        .clickable { onIntent(DownloaderIntent.SetLanguage(lang)) }
                        .padding(vertical = 6.dp),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        text = label,
                        style = MaterialTheme.typography.labelMedium,
                        color = if (active) palette.onAccent else palette.muted,
                    )
                }
            }
        }

        Spacer(Modifier.height(6.dp))

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(shape)
                .clickable { onIntent(DownloaderIntent.OpenSettings(true)) }
                .padding(horizontal = 10.dp, vertical = 9.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text("⚙", color = palette.muted, fontSize = 14.sp)
            Text(
                text = strings.settings,
                style = MaterialTheme.typography.bodyMedium,
                color = palette.foreground,
            )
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
            .padding(horizontal = 14.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Box(
                    modifier = Modifier
                        .size(28.dp)
                        .clip(RoundedCornerShape(8.dp))
                        .background(palette.accent),
                    contentAlignment = Alignment.Center,
                ) {
                    Text("↓", color = palette.onAccent, fontWeight = FontWeight.Bold)
                }
                Text(
                    text = strings.appTitle,
                    style = MaterialTheme.typography.titleMedium,
                    color = palette.foreground,
                    fontWeight = FontWeight.Bold,
                )
                StatusDot(
                    color = if (state.daemonConnected) palette.success else palette.warning,
                    label = if (state.daemonConnected) strings.daemonConnected else "Offline",
                    palette = palette,
                )
            }
            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                TextButton(
                    onClick = {
                        val next = if (strings.isRtl) AppLanguage.EN else AppLanguage.FA
                        onIntent(DownloaderIntent.SetLanguage(next))
                    },
                    contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp),
                ) {
                    Text(if (strings.isRtl) "EN" else "FA", color = palette.muted)
                }
                TextButton(
                    onClick = { onIntent(DownloaderIntent.OpenSettings(true)) },
                    contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp),
                ) {
                    Text("⚙", color = palette.foreground, fontSize = 15.sp)
                }
            }
        }
        Row(
            modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            DownloadCategory.entries.forEach { cat ->
                SegmentChip(
                    label = strings.categoryNames[cat] ?: cat.wireName,
                    selected = state.selectedCategory == cat,
                    palette = palette,
                    onClick = { onIntent(DownloaderIntent.SelectCategory(cat)) },
                )
            }
        }
        HorizontalDivider(color = palette.border)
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
    val draft = state.draft
    val useFa = state.settings.usePersianDigits
    val cardShape = RoundedCornerShape(palette.cornerRadiusDp.dp)

    LazyColumn(
        modifier = modifier,
        contentPadding = PaddingValues(horizontal = if (isWide) 24.dp else 14.dp, vertical = 18.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        // Offline banner
        if (!state.daemonConnected) {
            item(key = "offline_banner") {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(cardShape)
                        .background(palette.warning.copy(alpha = 0.11f))
                        .border(1.dp, palette.warning.copy(alpha = 0.35f), cardShape)
                        .padding(horizontal = 14.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(
                        text = strings.daemonOffline,
                        style = MaterialTheme.typography.bodySmall,
                        color = palette.foreground,
                        modifier = Modifier.weight(1f),
                    )
                    TextButton(onClick = { onIntent(DownloaderIntent.Refresh) }) {
                        Text(strings.refresh, color = palette.warning)
                    }
                }
            }
        }

        // Error banner
        state.errorMessage?.let { msg ->
            item(key = "error_banner") {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(cardShape)
                        .background(palette.danger.copy(alpha = 0.12f))
                        .border(1.dp, palette.danger.copy(alpha = 0.4f), cardShape)
                        .padding(horizontal = 14.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(
                        text = msg,
                        style = MaterialTheme.typography.bodySmall,
                        color = palette.foreground,
                        modifier = Modifier.weight(1f),
                    )
                    TextButton(onClick = { onIntent(DownloaderIntent.DismissError) }) {
                        Text(strings.done, color = palette.danger)
                    }
                }
            }
        }

        // Hero URL Fetch Card
        item(key = "hero_composer") {
            HeroComposerCard(
                state = state,
                strings = strings,
                palette = palette,
                isWide = isWide,
                onIntent = onIntent,
            )
        }

        // Inline Format Inspector when a URL has been fetched
        draft.resolvedMedia?.let { media ->
            item(key = "inspector") {
                FormatInspectorCard(
                    media = media,
                    state = state,
                    strings = strings,
                    palette = palette,
                    isWide = isWide,
                    onIntent = onIntent,
                )
            }
        }

        // Queue Header + Search
        item(key = "queue_header") {
            Row(
                modifier = Modifier.fillMaxWidth().padding(top = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Text(
                    text = strings.categoryNames[state.selectedCategory] ?: "All",
                    style = MaterialTheme.typography.titleMedium,
                    color = palette.foreground,
                )
                PillBadge(
                    text = localizeDigits("${state.visibleJobs.size}", useFa),
                    bg = palette.elevated,
                    fg = palette.muted,
                )
                Spacer(Modifier.weight(1f))
                CompactInputBox(
                    value = state.searchQuery,
                    onValueChange = { onIntent(DownloaderIntent.UpdateSearch(it)) },
                    placeholder = strings.searchPlaceholder,
                    palette = palette,
                    modifier = Modifier.width(if (isWide) 240.dp else 150.dp),
                )
            }
        }

        if (state.visibleJobs.isEmpty()) {
            item(key = "empty") {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(cardShape)
                        .background(palette.surface)
                        .border(1.dp, palette.border, cardShape)
                        .padding(vertical = 44.dp, horizontal = 20.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Text(
                        text = strings.emptyTitle,
                        style = MaterialTheme.typography.titleMedium,
                        color = palette.foreground,
                    )
                    Text(
                        text = strings.emptySubtitle,
                        style = MaterialTheme.typography.bodySmall,
                        color = palette.muted,
                    )
                }
            }
        } else {
            items(state.visibleJobs, key = { it.id }) { job ->
                JobCard(
                    job = job,
                    strings = strings,
                    palette = palette,
                    usePersianDigits = useFa,
                    onPause = { onIntent(DownloaderIntent.PauseJob(job.id)) },
                    onResume = { onIntent(DownloaderIntent.ResumeJob(job.id)) },
                    onRemove = { onIntent(DownloaderIntent.RemoveJob(job.id)) },
                )
            }
        }
    }
}

@Composable
private fun HeroComposerCard(
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    isWide: Boolean,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val draft = state.draft
    val cardShape = RoundedCornerShape(palette.cornerRadiusDp.dp)

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(cardShape)
            .background(palette.surface)
            .border(1.dp, palette.border, cardShape)
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        if (isWide) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                CompactInputBox(
                    value = draft.url,
                    onValueChange = { onIntent(DownloaderIntent.UpdateDraftUrl(it)) },
                    placeholder = strings.urlLabel,
                    palette = palette,
                    modifier = Modifier.weight(1f),
                    heightDp = 42,
                )
                Button(
                    enabled = !draft.isFetching && draft.url.isNotBlank(),
                    onClick = { onIntent(DownloaderIntent.FetchUrl) },
                    shape = RoundedCornerShape(8.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = palette.accent,
                        contentColor = palette.onAccent,
                    ),
                    modifier = Modifier.height(42.dp),
                ) {
                    if (draft.isFetching) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(15.dp),
                            color = palette.onAccent,
                            strokeWidth = 2.dp,
                        )
                        Spacer(Modifier.width(8.dp))
                        Text(strings.fetching)
                    } else {
                        Text(strings.fetch)
                    }
                }
            }
        } else {
            CompactInputBox(
                value = draft.url,
                onValueChange = { onIntent(DownloaderIntent.UpdateDraftUrl(it)) },
                placeholder = strings.urlLabel,
                palette = palette,
                modifier = Modifier.fillMaxWidth(),
                heightDp = 42,
            )
            Button(
                enabled = !draft.isFetching && draft.url.isNotBlank(),
                onClick = { onIntent(DownloaderIntent.FetchUrl) },
                shape = RoundedCornerShape(8.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = palette.accent,
                    contentColor = palette.onAccent,
                ),
                modifier = Modifier.fillMaxWidth().height(42.dp),
            ) {
                if (draft.isFetching) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(15.dp),
                        color = palette.onAccent,
                        strokeWidth = 2.dp,
                    )
                    Spacer(Modifier.width(8.dp))
                    Text(strings.fetching)
                } else {
                    Text(strings.fetch)
                }
            }
        }

        draft.fetchError?.let { err ->
            Text(
                text = err,
                style = MaterialTheme.typography.bodySmall,
                color = palette.danger,
            )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun FormatInspectorCard(
    media: ResolvedMedia,
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    isWide: Boolean,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val draft = state.draft
    val useFa = state.settings.usePersianDigits
    val cardShape = RoundedCornerShape(palette.cornerRadiusDp.dp)
    val audioSkipped = draft.selectedVideo?.kind == "progressive" && draft.outputMode == OutputMode.MERGE

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(cardShape)
            .background(palette.surface)
            .border(1.dp, palette.accent.copy(alpha = 0.4f), cardShape)
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        // Media title & meta
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.Top,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = media.title,
                    style = MaterialTheme.typography.titleMedium,
                    color = palette.foreground,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    media.uploader?.let { PillBadge(it, palette.elevated, palette.muted) }
                    formatDuration(media.durationSeconds).takeIf { it.isNotBlank() }?.let {
                        PillBadge(localizeDigits(it, useFa), palette.elevated, palette.muted)
                    }
                    if (media.chaptersCount > 0) {
                        PillBadge(
                            localizeDigits("${strings.chaptersPrefix}: ${media.chaptersCount}", useFa),
                            palette.accent.copy(alpha = 0.14f),
                            palette.accent,
                        )
                    }
                }
            }
            TextButton(onClick = { onIntent(DownloaderIntent.UpdateDraftUrl("")) }) {
                Text("✕", color = palette.muted)
            }
        }

        // Compact segmented bars: Filter + Ranking Profile
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            SegmentedBar(
                options = listOf(
                    VideoFilter.ALL to strings.filterAll,
                    VideoFilter.WITH_SOUND to strings.filterWithSound,
                    VideoFilter.VIDEO_ONLY to strings.filterVideoOnly,
                ),
                selected = draft.videoFilter,
                palette = palette,
                onSelect = { onIntent(DownloaderIntent.UpdateDraftVideoFilter(it)) },
            )
            SegmentedBar(
                options = listOf(
                    RankingProfile.QUALITY to "AV1/VP9",
                    RankingProfile.COMPATIBILITY to "H.264/AAC",
                ),
                selected = draft.rankingProfile,
                palette = palette,
                onSelect = { onIntent(DownloaderIntent.UpdateDraftProfile(it)) },
            )
        }

        // Video & Audio pickers (2-column on desktop, stacked on mobile)
        val showVideo = draft.outputMode == OutputMode.MERGE || draft.outputMode == OutputMode.BOTH
        if (isWide && showVideo) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                VideoPickerColumn(
                    videos = draft.filteredVideos,
                    selectedId = draft.selectedVideoId,
                    strings = strings,
                    palette = palette,
                    useFa = useFa,
                    onSelect = { onIntent(DownloaderIntent.SelectVideoFormat(it)) },
                    modifier = Modifier.weight(1f),
                )
                AudioPickerColumn(
                    audios = media.audios,
                    selectedId = draft.selectedAudioId,
                    skipped = audioSkipped,
                    strings = strings,
                    palette = palette,
                    useFa = useFa,
                    onSelect = { onIntent(DownloaderIntent.SelectAudioFormat(it)) },
                    modifier = Modifier.weight(1f),
                )
            }
        } else {
            if (showVideo) {
                VideoPickerColumn(
                    videos = draft.filteredVideos,
                    selectedId = draft.selectedVideoId,
                    strings = strings,
                    palette = palette,
                    useFa = useFa,
                    onSelect = { onIntent(DownloaderIntent.SelectVideoFormat(it)) },
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            AudioPickerColumn(
                audios = media.audios,
                selectedId = draft.selectedAudioId,
                skipped = audioSkipped,
                strings = strings,
                palette = palette,
                useFa = useFa,
                onSelect = { onIntent(DownloaderIntent.SelectAudioFormat(it)) },
                modifier = Modifier.fillMaxWidth(),
            )
        }

        // Output Mode + Subtitles
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            SegmentedBar(
                options = listOf(
                    OutputMode.MERGE to strings.outputMerge,
                    OutputMode.BOTH to strings.outputBoth,
                    OutputMode.AUDIO_COPY to strings.outputAudioCopy,
                    OutputMode.AUDIO_ONLY to strings.outputMp3,
                ),
                selected = draft.outputMode,
                palette = palette,
                onSelect = { onIntent(DownloaderIntent.UpdateDraftOutputMode(it)) },
            )

            if (media.subtitles.isNotEmpty()) {
                val activeSubs = draft.subLangs.split(',').map { it.trim() }.filter { it.isNotEmpty() }.toSet()
                val uniqueSubs = media.subtitles.distinctBy { it.lang }.take(12)
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    uniqueSubs.forEach { sub ->
                        SegmentChip(
                            label = if (sub.isAuto) "${sub.lang} · ${strings.autoTag}" else sub.lang,
                            selected = sub.lang in activeSubs,
                            palette = palette,
                            onClick = { onIntent(DownloaderIntent.ToggleSubtitleLang(sub.lang)) },
                        )
                    }
                }
            }

            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                InlineToggle(strings.dualSubs, draft.dualSubs, palette) {
                    onIntent(DownloaderIntent.ToggleDraftDualSubs(it))
                }
                InlineToggle(strings.embedSubs, draft.embedSubs, palette) {
                    onIntent(DownloaderIntent.ToggleDraftEmbedSubs(it))
                }
                InlineToggle(strings.embedChapters, draft.embedChapters, palette) {
                    onIntent(DownloaderIntent.ToggleDraftEmbedChapters(it))
                }
                InlineToggle(strings.utf8Bom, draft.subBom, palette) {
                    onIntent(DownloaderIntent.ToggleDraftSubBom(it))
                }
            }
        }

        HorizontalDivider(color = palette.border)

        // Sticky CTA footer
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Column {
                val est = formatBytes(draft.estimatedBytes)
                Text(
                    text = localizeDigits("${strings.estSizePrefix}: $est", useFa),
                    style = MaterialTheme.typography.titleMedium,
                    color = palette.foreground,
                )
                val copyLabel = if (draft.outputMode == OutputMode.AUDIO_ONLY) "MP3 transcode" else "Lossless stream copy"
                Text(
                    text = copyLabel,
                    style = MaterialTheme.typography.labelSmall,
                    color = if (draft.outputMode == OutputMode.AUDIO_ONLY) palette.warning else palette.success,
                )
            }
            Button(
                enabled = draft.url.isNotBlank() && !draft.isFetching,
                onClick = { onIntent(DownloaderIntent.SubmitDraft) },
                shape = RoundedCornerShape(8.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = palette.accent,
                    contentColor = palette.onAccent,
                ),
                modifier = Modifier.height(40.dp),
                contentPadding = PaddingValues(horizontal = 22.dp),
            ) {
                Text(strings.queueDownload, fontWeight = FontWeight.SemiBold)
            }
        }
    }
}

@Composable
private fun VideoPickerColumn(
    videos: List<VideoFormatOption>,
    selectedId: String?,
    strings: AppStrings,
    palette: DownloaderPalette,
    useFa: Boolean,
    onSelect: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier, verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(strings.videoStreams, style = MaterialTheme.typography.labelMedium, color = palette.muted)
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(max = 220.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(5.dp),
        ) {
            videos.take(10).forEach { v ->
                val isSel = selectedId == v.formatId
                val rowShape = RoundedCornerShape(8.dp)
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(rowShape)
                        .background(if (isSel) palette.accent.copy(alpha = 0.14f) else palette.elevated)
                        .border(1.dp, if (isSel) palette.accent else palette.border, rowShape)
                        .clickable { onSelect(v.formatId) }
                        .padding(horizontal = 10.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        Text(
                            text = localizeDigits(v.resolution, useFa),
                            style = MaterialTheme.typography.bodySmall,
                            fontWeight = FontWeight.Bold,
                            color = if (isSel) palette.accent else palette.foreground,
                        )
                        v.vcodecFamily?.let { PillBadge(it.uppercase(), palette.surface, palette.muted) }
                        if (v.isHdr) PillBadge(v.dynamicRange ?: "HDR", palette.warning.copy(alpha = 0.2f), palette.warning)
                        if (v.kind == "progressive") PillBadge(strings.filterWithSound, palette.success.copy(alpha = 0.16f), palette.success)
                        if (v.hasDrm) PillBadge("DRM", palette.danger.copy(alpha = 0.2f), palette.danger)
                    }
                    Text(
                        text = localizeDigits(formatBytes(v.filesize), useFa),
                        style = MaterialTheme.typography.labelSmall,
                        color = palette.muted,
                    )
                }
            }
        }
    }
}

@Composable
private fun AudioPickerColumn(
    audios: List<AudioFormatOption>,
    selectedId: String?,
    skipped: Boolean,
    strings: AppStrings,
    palette: DownloaderPalette,
    useFa: Boolean,
    onSelect: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier = modifier, verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(strings.audioStreams, style = MaterialTheme.typography.labelMedium, color = palette.muted)
        if (skipped) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(8.dp))
                    .background(palette.elevated)
                    .border(1.dp, palette.border, RoundedCornerShape(8.dp))
                    .padding(12.dp),
            ) {
                Text(strings.audioEmbeddedHint, style = MaterialTheme.typography.bodySmall, color = palette.muted)
            }
        } else {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(max = 220.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(5.dp),
            ) {
                audios.take(8).forEach { a ->
                    val isSel = selectedId == a.formatId
                    val rowShape = RoundedCornerShape(8.dp)
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(rowShape)
                            .background(if (isSel) palette.accent.copy(alpha = 0.14f) else palette.elevated)
                            .border(1.dp, if (isSel) palette.accent else palette.border, rowShape)
                            .clickable { onSelect(a.formatId) }
                            .padding(horizontal = 10.dp, vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween,
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            Text(
                                text = localizeDigits("${(a.abrKbps ?: 0.0).toInt()}k", useFa),
                                style = MaterialTheme.typography.bodySmall,
                                fontWeight = FontWeight.Bold,
                                color = if (isSel) palette.accent else palette.foreground,
                            )
                            a.acodecFamily?.let { PillBadge(it.uppercase(), palette.surface, palette.muted) }
                            a.language?.let { PillBadge(it, palette.surface, palette.muted) }
                            if (a.isOriginalAudio) PillBadge(strings.originalTag, palette.success.copy(alpha = 0.16f), palette.success)
                            if (a.isDrc) PillBadge("DRC", palette.warning.copy(alpha = 0.2f), palette.warning)
                        }
                        Text(
                            text = localizeDigits(formatBytes(a.filesize), useFa),
                            style = MaterialTheme.typography.labelSmall,
                            color = palette.muted,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun JobCard(
    job: DownloadJob,
    strings: AppStrings,
    palette: DownloaderPalette,
    usePersianDigits: Boolean,
    onPause: () -> Unit,
    onResume: () -> Unit,
    onRemove: () -> Unit,
) {
    val shape = RoundedCornerShape(palette.cornerRadiusDp.dp)
    val pct = localizeDigits("${(job.progress * 100).toInt()}%", usePersianDigits)
    val statusColor = when (job.status) {
        JobStatus.COMPLETED -> palette.success
        JobStatus.FAILED, JobStatus.CANCELLED -> palette.danger
        JobStatus.PAUSED, JobStatus.WAITING_NETWORK -> palette.warning
        else -> palette.accent
    }

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(palette.surface)
            .border(1.dp, palette.border, shape)
            .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Row(
                modifier = Modifier.weight(1f),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Box(
                    modifier = Modifier
                        .size(8.dp)
                        .clip(CircleShape)
                        .background(categoryColor(job.category, palette)),
                )
                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(
                        text = job.title.ifBlank { job.url },
                        style = MaterialTheme.typography.titleMedium,
                        color = palette.foreground,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        PillBadge(
                            text = strings.statusNames[job.status] ?: job.status.name,
                            bg = statusColor.copy(alpha = 0.14f),
                            fg = statusColor,
                        )
                        Text(
                            text = pct,
                            style = MaterialTheme.typography.labelSmall,
                            color = palette.muted,
                        )
                        job.totalBytes?.let { total ->
                            Text(
                                text = localizeDigits("${formatBytes(job.downloadedBytes)} / ${formatBytes(total)}", usePersianDigits),
                                style = MaterialTheme.typography.labelSmall,
                                color = palette.muted,
                            )
                        }
                    }
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                if (job.isActive) {
                    OutlinedButton(
                        onClick = onPause,
                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                        modifier = Modifier.height(32.dp),
                    ) { Text(strings.pause, style = MaterialTheme.typography.labelMedium) }
                } else if (job.status == JobStatus.PAUSED || job.status == JobStatus.FAILED) {
                    OutlinedButton(
                        onClick = onResume,
                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
                        modifier = Modifier.height(32.dp),
                    ) { Text(strings.resume, style = MaterialTheme.typography.labelMedium) }
                }
                TextButton(
                    onClick = onRemove,
                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                    modifier = Modifier.height(32.dp),
                ) { Text(strings.remove, color = palette.muted, style = MaterialTheme.typography.labelMedium) }
            }
        }
        LinearProgressIndicator(
            progress = { job.progress },
            color = statusColor,
            trackColor = palette.elevated,
            modifier = Modifier
                .fillMaxWidth()
                .height(5.dp)
                .clip(RoundedCornerShape(99.dp)),
        )
        job.error?.let { err ->
            Text(text = err, style = MaterialTheme.typography.bodySmall, color = palette.danger, maxLines = 2)
        }
    }
}

@Composable
private fun SettingsDialog(
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val s = state.settings
    AlertDialog(
        onDismissRequest = { onIntent(DownloaderIntent.OpenSettings(false)) },
        containerColor = palette.surface,
        title = { Text(strings.settings, color = palette.foreground) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(strings.languageLabel, style = MaterialTheme.typography.labelMedium, color = palette.muted)
                SegmentedBar(
                    options = listOf(
                        AppLanguage.SYSTEM to "System",
                        AppLanguage.EN to "English",
                        AppLanguage.FA to "فارسی",
                    ),
                    selected = s.language,
                    palette = palette,
                    onSelect = { onIntent(DownloaderIntent.SetLanguage(it)) },
                )
                InlineToggle(strings.persianDigits, s.usePersianDigits, palette) {
                    onIntent(DownloaderIntent.SetPersianDigits(it))
                }
                OutlinedTextField(
                    value = s.speedLimitKbps.toString(),
                    onValueChange = { raw ->
                        onIntent(DownloaderIntent.SetSpeedLimitKbps(raw.filter { it.isDigit() }.toIntOrNull() ?: 0))
                    },
                    label = { Text(strings.speedLimitLabel) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = s.proxyUrl,
                    onValueChange = { onIntent(DownloaderIntent.SetProxyUrl(it)) },
                    label = { Text(strings.proxyLabel) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Text(strings.postActionLabel, style = MaterialTheme.typography.labelMedium, color = palette.muted)
                SegmentedBar(
                    options = PostAction.entries.map { it to (strings.postActionNames[it] ?: it.wireName) },
                    selected = s.postAction,
                    palette = palette,
                    onSelect = { onIntent(DownloaderIntent.SetPostAction(it)) },
                )
            }
        },
        confirmButton = {
            Button(onClick = { onIntent(DownloaderIntent.OpenSettings(false)) }) { Text(strings.done) }
        },
    )
}

@Composable
private fun <T> SegmentedBar(
    options: List<Pair<T, String>>,
    selected: T,
    palette: DownloaderPalette,
    onSelect: (T) -> Unit,
) {
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(8.dp))
            .background(palette.elevated)
            .border(1.dp, palette.border, RoundedCornerShape(8.dp))
            .horizontalScroll(rememberScrollState())
            .padding(3.dp),
        horizontalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        options.forEach { (value, label) ->
            val isSel = value == selected
            Box(
                modifier = Modifier
                    .clip(RoundedCornerShape(6.dp))
                    .background(if (isSel) palette.accent else Color.Transparent)
                    .clickable { onSelect(value) }
                    .padding(horizontal = 10.dp, vertical = 6.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = label,
                    style = MaterialTheme.typography.labelMedium,
                    color = if (isSel) palette.onAccent else palette.muted,
                    maxLines = 1,
                )
            }
        }
    }
}

@Composable
private fun SegmentChip(
    label: String,
    selected: Boolean,
    palette: DownloaderPalette,
    onClick: () -> Unit,
) {
    val shape = RoundedCornerShape(99.dp)
    Box(
        modifier = Modifier
            .clip(shape)
            .background(if (selected) palette.accent else palette.elevated)
            .border(1.dp, if (selected) palette.accent else palette.border, shape)
            .clickable(onClick = onClick)
            .padding(horizontal = 11.dp, vertical = 5.dp),
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = if (selected) palette.onAccent else palette.foreground,
        )
    }
}

@Composable
private fun PillBadge(text: String, bg: Color, fg: Color) {
    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(5.dp))
            .background(bg)
            .padding(horizontal = 6.dp, vertical = 2.dp),
    ) {
        Text(text = text, style = MaterialTheme.typography.labelSmall, color = fg, maxLines = 1)
    }
}

@Composable
private fun StatusDot(color: Color, label: String, palette: DownloaderPalette) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(5.dp),
    ) {
        Box(modifier = Modifier.size(7.dp).clip(CircleShape).background(color))
        Text(label, style = MaterialTheme.typography.labelSmall, color = palette.muted)
    }
}

@Composable
private fun InlineToggle(
    label: String,
    checked: Boolean,
    palette: DownloaderPalette,
    onCheckedChange: (Boolean) -> Unit,
) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.clickable { onCheckedChange(!checked) },
    ) {
        Checkbox(
            checked = checked,
            onCheckedChange = onCheckedChange,
            modifier = Modifier.size(20.dp),
        )
        Spacer(Modifier.width(6.dp))
        Text(label, style = MaterialTheme.typography.bodySmall, color = palette.foreground)
    }
}

@Composable
private fun CompactInputBox(
    value: String,
    onValueChange: (String) -> Unit,
    placeholder: String,
    palette: DownloaderPalette,
    modifier: Modifier = Modifier,
    heightDp: Int = 36,
) {
    val shape = RoundedCornerShape(8.dp)
    Box(
        modifier = modifier
            .height(heightDp.dp)
            .clip(shape)
            .background(palette.elevated)
            .border(1.dp, palette.border, shape)
            .padding(horizontal = 12.dp),
        contentAlignment = Alignment.CenterStart,
    ) {
        if (value.isEmpty()) {
            Text(
                text = placeholder,
                style = MaterialTheme.typography.bodyMedium,
                color = palette.muted,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        BasicTextField(
            value = value,
            onValueChange = onValueChange,
            singleLine = true,
            cursorBrush = SolidColor(palette.accent),
            textStyle = TextStyle(
                color = palette.foreground,
                fontSize = 13.5.sp,
            ),
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

private fun categoryColor(category: DownloadCategory, palette: DownloaderPalette): Color = when (category) {
    DownloadCategory.VIDEO -> palette.accent
    DownloadCategory.AUDIO -> palette.success
    DownloadCategory.SUBTITLES -> palette.warning
    DownloadCategory.ARCHIVES -> Color(0xFF8B5CF6)
    DownloadCategory.DOCUMENTS -> Color(0xFF06B6D4)
    DownloadCategory.PROGRAMS -> Color(0xFFEC4899)
    else -> palette.muted
}

private fun formatBytes(bytes: Long?): String {
    if (bytes == null || bytes <= 0L) return "?"
    val kb = bytes / 1024.0
    val mb = kb / 1024.0
    val gb = mb / 1024.0
    return when {
        gb >= 1.0 -> "${((gb * 10).toInt() / 10.0)} GiB"
        mb >= 1.0 -> "${((mb * 10).toInt() / 10.0)} MiB"
        else -> "${kb.toInt()} KiB"
    }
}

private fun formatDuration(seconds: Int?): String {
    if (seconds == null || seconds <= 0) return ""
    val h = seconds / 3600
    val m = (seconds % 3600) / 60
    val s = seconds % 60
    val ms = m.toString().padStart(2, '0')
    val ss = s.toString().padStart(2, '0')
    return if (h > 0) "$h:$ms:$ss" else "$m:$ss"
}

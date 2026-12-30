package dev.ytdl.shared.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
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
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import dev.ytdl.shared.i18n.AppStrings
import dev.ytdl.shared.i18n.localizeDigits
import dev.ytdl.shared.i18n.stringsFor
import dev.ytdl.shared.model.AppLanguage
import dev.ytdl.shared.model.DownloadCategory
import dev.ytdl.shared.model.DownloadJob
import dev.ytdl.shared.model.JobStatus
import dev.ytdl.shared.model.OutputMode
import dev.ytdl.shared.model.PostAction
import dev.ytdl.shared.model.RankingProfile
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
    val radius = RoundedCornerShape(palette.cornerRadiusDp.dp)

    DownloaderTheme(palette = palette) {
        CompositionLocalProvider(LocalLayoutDirection provides direction) {
            Surface(
                modifier = Modifier.fillMaxSize(),
                color = MaterialTheme.colorScheme.background,
            ) {
                Row(modifier = Modifier.fillMaxSize()) {
                    Sidebar(
                        selected = state.selectedCategory,
                        strings = strings,
                        palette = palette,
                        onSelect = { onIntent(DownloaderIntent.SelectCategory(it)) },
                        onOpenSettings = { onIntent(DownloaderIntent.OpenSettings(true)) },
                    )
                    Column(
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight()
                            .padding(20.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        TopBar(
                            state = state,
                            strings = strings,
                            palette = palette,
                            onIntent = onIntent,
                        )
                        state.errorMessage?.let { msg ->
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(radius)
                                    .background(palette.danger.copy(alpha = 0.14f))
                                    .border(1.dp, palette.danger.copy(alpha = 0.45f), radius)
                                    .padding(horizontal = 12.dp, vertical = 8.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween,
                            ) {
                                Text(text = msg, color = palette.foreground)
                                TextButton(onClick = { onIntent(DownloaderIntent.DismissError) }) {
                                    Text(strings.done)
                                }
                            }
                        }
                        if (state.visibleJobs.isEmpty()) {
                            Box(
                                modifier = Modifier.fillMaxSize(),
                                contentAlignment = Alignment.Center,
                            ) {
                                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                    Text(
                                        text = strings.emptyTitle,
                                        style = MaterialTheme.typography.titleMedium,
                                        color = palette.foreground,
                                        fontWeight = FontWeight.SemiBold,
                                    )
                                    Spacer(Modifier.height(6.dp))
                                    Text(
                                        text = strings.emptySubtitle,
                                        color = palette.muted,
                                    )
                                }
                            }
                        } else {
                            LazyColumn(
                                modifier = Modifier.fillMaxSize(),
                                verticalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                items(state.visibleJobs, key = { it.id }) { job ->
                                    JobCard(
                                        job = job,
                                        strings = strings,
                                        palette = palette,
                                        usePersianDigits = state.settings.usePersianDigits,
                                        onPause = { onIntent(DownloaderIntent.PauseJob(job.id)) },
                                        onResume = { onIntent(DownloaderIntent.ResumeJob(job.id)) },
                                        onRemove = { onIntent(DownloaderIntent.RemoveJob(job.id)) },
                                    )
                                }
                            }
                        }
                    }
                }
            }

            if (state.addDialogOpen) {
                AddUrlDialog(
                    state = state,
                    strings = strings,
                    onIntent = onIntent,
                )
            }
            if (state.settingsOpen) {
                SettingsDialog(
                    state = state,
                    strings = strings,
                    onIntent = onIntent,
                )
            }
        }
    }
}

@Composable
private fun Sidebar(
    selected: DownloadCategory,
    strings: AppStrings,
    palette: DownloaderPalette,
    onSelect: (DownloadCategory) -> Unit,
    onOpenSettings: () -> Unit,
) {
    Column(
        modifier = Modifier
            .width(196.dp)
            .fillMaxHeight()
            .background(palette.surface)
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Text(
            text = strings.appTitle,
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Bold,
            color = palette.foreground,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 10.dp),
        )
        DownloadCategory.entries.forEach { category ->
            val isSelected = category == selected
            val shape = RoundedCornerShape(palette.cornerRadiusDp.dp)
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clip(shape)
                    .background(if (isSelected) palette.accent.copy(alpha = 0.16f) else palette.surface)
                    .clickable { onSelect(category) }
                    .padding(horizontal = 12.dp, vertical = 8.dp),
            ) {
                Text(
                    text = strings.categoryNames[category] ?: category.wireName,
                    color = if (isSelected) palette.accent else palette.foreground,
                    fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                )
            }
        }
        Spacer(Modifier.weight(1f))
        OutlinedButton(
            onClick = onOpenSettings,
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text(strings.settings)
        }
    }
}

@Composable
private fun TopBar(
    state: DownloaderState,
    strings: AppStrings,
    palette: DownloaderPalette,
    onIntent: (DownloaderIntent) -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        OutlinedTextField(
            value = state.searchQuery,
            onValueChange = { onIntent(DownloaderIntent.UpdateSearch(it)) },
            placeholder = { Text(strings.searchPlaceholder) },
            singleLine = true,
            modifier = Modifier.weight(1f),
        )
        Text(
            text = if (state.daemonConnected) strings.daemonConnected else strings.daemonOffline,
            color = if (state.daemonConnected) palette.success else palette.warning,
            style = MaterialTheme.typography.labelMedium,
        )
        OutlinedButton(onClick = { onIntent(DownloaderIntent.Refresh) }) {
            Text(strings.refresh)
        }
        Button(onClick = { onIntent(DownloaderIntent.OpenAddDialog()) }) {
            Text(strings.addUrl)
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
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(palette.surface)
            .border(1.dp, palette.border, shape)
            .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = job.title.ifBlank { job.url },
                    color = palette.foreground,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                )
                Text(
                    text = "${strings.statusNames[job.status] ?: job.status.name} · $pct",
                    color = palette.muted,
                    style = MaterialTheme.typography.bodySmall,
                )
            }
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                if (job.isActive) {
                    OutlinedButton(onClick = onPause) { Text(strings.pause) }
                } else if (job.status == JobStatus.PAUSED || job.status == JobStatus.FAILED) {
                    OutlinedButton(onClick = onResume) { Text(strings.resume) }
                }
                TextButton(onClick = onRemove) { Text(strings.remove) }
            }
        }
        LinearProgressIndicator(
            progress = { job.progress },
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

@Composable
private fun AddUrlDialog(
    state: DownloaderState,
    strings: AppStrings,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val draft = state.draft
    AlertDialog(
        onDismissRequest = { onIntent(DownloaderIntent.CloseAddDialog) },
        title = { Text(strings.addUrl) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedTextField(
                    value = draft.url,
                    onValueChange = { onIntent(DownloaderIntent.UpdateDraftUrl(it)) },
                    label = { Text(strings.urlLabel) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    RankingProfile.entries.forEach { profile ->
                        val label = if (profile == RankingProfile.QUALITY) strings.profileQuality else strings.profileCompat
                        val selected = draft.rankingProfile == profile
                        if (selected) {
                            Button(onClick = { onIntent(DownloaderIntent.UpdateDraftProfile(profile)) }) { Text(label) }
                        } else {
                            OutlinedButton(onClick = { onIntent(DownloaderIntent.UpdateDraftProfile(profile)) }) { Text(label) }
                        }
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    OutputMode.entries.forEach { mode ->
                        val label = when (mode) {
                            OutputMode.MERGE -> strings.outputMerge
                            OutputMode.BOTH -> strings.outputBoth
                            OutputMode.AUDIO_COPY -> strings.outputAudioCopy
                            OutputMode.AUDIO_ONLY -> strings.outputMp3
                        }
                        if (draft.outputMode == mode) {
                            Button(onClick = { onIntent(DownloaderIntent.UpdateDraftOutputMode(mode)) }) { Text(label) }
                        } else {
                            OutlinedButton(onClick = { onIntent(DownloaderIntent.UpdateDraftOutputMode(mode)) }) { Text(label) }
                        }
                    }
                }
                OutlinedTextField(
                    value = draft.subLangs,
                    onValueChange = { onIntent(DownloaderIntent.UpdateDraftSubLangs(it)) },
                    label = { Text(strings.subtitlesLabel) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(
                        checked = draft.dualSubs,
                        onCheckedChange = { onIntent(DownloaderIntent.ToggleDraftDualSubs(it)) },
                    )
                    Text(strings.dualSubs)
                    Spacer(Modifier.width(12.dp))
                    Checkbox(
                        checked = draft.embedSubs,
                        onCheckedChange = { onIntent(DownloaderIntent.ToggleDraftEmbedSubs(it)) },
                    )
                    Text(strings.embedSubs)
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(
                        checked = draft.embedChapters,
                        onCheckedChange = { onIntent(DownloaderIntent.ToggleDraftEmbedChapters(it)) },
                    )
                    Text(strings.embedChapters)
                    Spacer(Modifier.width(12.dp))
                    Checkbox(
                        checked = draft.subBom,
                        onCheckedChange = { onIntent(DownloaderIntent.ToggleDraftSubBom(it)) },
                    )
                    Text(strings.utf8Bom)
                }
            }
        },
        confirmButton = {
            Button(onClick = { onIntent(DownloaderIntent.SubmitDraft) }) { Text(strings.queueDownload) }
        },
        dismissButton = {
            TextButton(onClick = { onIntent(DownloaderIntent.CloseAddDialog) }) { Text(strings.cancel) }
        },
    )
}

@Composable
private fun SettingsDialog(
    state: DownloaderState,
    strings: AppStrings,
    onIntent: (DownloaderIntent) -> Unit,
) {
    val s = state.settings
    AlertDialog(
        onDismissRequest = { onIntent(DownloaderIntent.OpenSettings(false)) },
        title = { Text(strings.settings) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(strings.languageLabel, fontWeight = FontWeight.SemiBold)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    AppLanguage.entries.forEach { lang ->
                        val label = when (lang) {
                            AppLanguage.SYSTEM -> "System"
                            AppLanguage.EN -> "English"
                            AppLanguage.FA -> "فارسی"
                        }
                        if (s.language == lang) {
                            Button(onClick = { onIntent(DownloaderIntent.SetLanguage(lang)) }) { Text(label) }
                        } else {
                            OutlinedButton(onClick = { onIntent(DownloaderIntent.SetLanguage(lang)) }) { Text(label) }
                        }
                    }
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(
                        checked = s.usePersianDigits,
                        onCheckedChange = { onIntent(DownloaderIntent.SetPersianDigits(it)) },
                    )
                    Text(strings.persianDigits)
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
                Text(strings.postActionLabel, fontWeight = FontWeight.SemiBold)
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    PostAction.entries.forEach { action ->
                        val label = strings.postActionNames[action] ?: action.wireName
                        if (s.postAction == action) {
                            Button(onClick = { onIntent(DownloaderIntent.SetPostAction(action)) }) { Text(label) }
                        } else {
                            OutlinedButton(onClick = { onIntent(DownloaderIntent.SetPostAction(action)) }) { Text(label) }
                        }
                    }
                }
            }
        },
        confirmButton = {
            Button(onClick = { onIntent(DownloaderIntent.OpenSettings(false)) }) { Text(strings.done) }
        },
    )
}

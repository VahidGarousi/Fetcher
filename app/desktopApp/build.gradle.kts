import org.jetbrains.compose.desktop.application.dsl.TargetFormat

plugins {
    alias(libs.plugins.kotlinMultiplatform)
    alias(libs.plugins.composeMultiplatform)
    alias(libs.plugins.composeCompiler)
}

kotlin {
    jvm("desktop")
    sourceSets {
        named("desktopMain").configure {
            dependencies {
                implementation(project(":shared"))
                implementation(compose.desktop.currentOs)
                implementation(libs.kotlinx.coroutines.swing)
            }
        }
    }
}

compose.desktop {
    application {
        mainClass = "dev.ytdl.desktop.MainKt"
        nativeDistributions {
            targetFormats(TargetFormat.AppImage, TargetFormat.Deb, TargetFormat.Dmg)
            packageName = "ytdl"
            packageVersion = "0.2.0"
            description = "Fast, resumable downloader with Persian and English support"
            vendor = "Vahid Garousi"
            linux {
                packageName = "ytdl"
                menuGroup = "Network"
                shortcut = true
            }
            macOS {
                bundleID = "dev.ytdl.app"
                dockName = "ytdl"
            }
        }
    }
}

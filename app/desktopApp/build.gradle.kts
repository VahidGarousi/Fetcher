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
            targetFormats(
                TargetFormat.AppImage,
                TargetFormat.Deb,
                TargetFormat.Dmg,
                TargetFormat.Msi,
                TargetFormat.Exe,
            )
            packageName = "Fetchly"
            packageVersion = "1.3.4"
            description = "Simple, fast YouTube & media downloader with smart format selection and in-app GitHub updates"
            vendor = "Vahid Garousi"
            modules("java.net.http")
            linux {
                packageName = "fetchly"
                menuGroup = "Network"
                shortcut = true
                iconFile.set(project.file("src/desktopMain/resources/fetchly.png"))
            }
            macOS {
                bundleID = "dev.fetchly.app"
                dockName = "Fetchly"
                iconFile.set(project.file("src/desktopMain/resources/fetchly.icns"))
            }
            windows {
                menuGroup = "Fetchly"
                shortcut = true
                dirChooser = true
                perUserInstall = true
                upgradeUuid = "58edc595-ddbe-4e80-8878-8d9d18a629a7"
                iconFile.set(project.file("src/desktopMain/resources/fetchly.ico"))
            }
        }
    }
}

rootProject.name = "ytdl"

pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        google()
        mavenCentral()
    }
}

include(":shared")
include(":desktopApp")
include(":androidApp")

project(":shared").projectDir = file("app/shared")
project(":desktopApp").projectDir = file("app/desktopApp")
project(":androidApp").projectDir = file("app/androidApp")

rootProject.name = "fetchly"

pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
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

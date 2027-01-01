import SwiftUI

struct RootView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        @Bindable var model = model
        ZStack {
            Color.launchBackground
                .ignoresSafeArea()
            WebContainer(model: model)
                .ignoresSafeArea()
            if !model.ready {
                LaunchCover()
                    .transition(.opacity)
            }
        }
        .animation(.easeOut(duration: 0.2), value: model.ready)
        .sheet(item: $model.safariItem) { item in
            SafariSheet(url: item.url)
                .ignoresSafeArea()
        }
        .sheet(item: $model.shareItem) { item in
            ShareSheet(item: item)
                .presentationDetents([.medium, .large])
        }
    }
}

/// Заставка, поки вебчастина розбирає базу.
private struct LaunchCover: View {
    var body: some View {
        ZStack {
            Color.launchBackground
                .ignoresSafeArea()
            VStack(spacing: 18) {
                Text("LEX_K")
                    .font(.system(size: 40, weight: .heavy, design: .rounded))
                    .foregroundStyle(.white)
                Text("Практика Верховного Суду")
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(.secondary)
                ProgressView()
                    .tint(.white)
                    .padding(.top, 8)
            }
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("LEX_K завантажується")
    }
}

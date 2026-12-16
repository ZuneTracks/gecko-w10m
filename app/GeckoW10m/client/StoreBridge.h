// StoreBridge.h -- supporting UniWeb with a Microsoft Store in-app purchase.
//
// The "Support UniWeb" row in about:preferences#about sends
//   {"id":N,"op":"store.support"}
// over the chrome bridge (client/DrmBridge.cpp routes it here). The shell
// asks the Store for the app's add-ons (Partner Center > the app > Add-ons;
// none are named here, whatever is published is offered), lets the user pick
// one if there are several, and runs the Store's own purchase dialog. A
// consumable is reported fulfilled straight away, so it can be bought again.
// The answer is
//   {"id":N,"op":"store.support","ok":true|false,"status":"..."}
#pragma once

#include <string>

#include <winrt/Windows.Data.Json.h>
#include <winrt/Windows.UI.Core.h>

namespace gecko_w10m::client {

void InstallStoreBridge(winrt::Windows::UI::Core::CoreDispatcher const& ui);

// On a worker thread in the multithreaded apartment, so it may wait. Always
// answers through send.
void OnStoreMessage(double id, std::wstring const& op,
                    winrt::Windows::Data::Json::JsonObject const& msg,
                    void (*send)(winrt::Windows::Data::Json::JsonObject const&));

}  // namespace gecko_w10m::client

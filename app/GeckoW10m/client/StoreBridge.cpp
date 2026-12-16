// StoreBridge.cpp -- see StoreBridge.h.
#include "pch.h"

#include "client/StoreBridge.h"

#include <objbase.h>

#include <atomic>
#include <future>
#include <memory>
#include <vector>

#include <winrt/Windows.Foundation.Metadata.h>
#include <winrt/Windows.Services.Store.h>
#include <winrt/Windows.UI.Popups.h>

#include "client/Log.h"

using winrt::hstring;
using winrt::Windows::Data::Json::JsonObject;
using winrt::Windows::Data::Json::JsonValue;
using winrt::Windows::Foundation::IAsyncOperation;
using winrt::Windows::Services::Store::StoreContext;
using winrt::Windows::Services::Store::StoreProduct;
using winrt::Windows::Services::Store::StorePurchaseStatus;
using winrt::Windows::UI::Core::CoreDispatcher;
using winrt::Windows::UI::Core::CoreDispatcherPriority;
namespace xaml = winrt::Windows::UI::Xaml;
namespace controls = winrt::Windows::UI::Xaml::Controls;

namespace gecko_w10m::client {

namespace {

CoreDispatcher gUi{nullptr};
std::atomic<bool> gBusy{false};

constexpr wchar_t kTitle[] = L"Support UniWeb";

// Runs fn on the UI thread and waits for what it returns.
template <typename T, typename F>
T OnUi(F fn) {
  auto done = std::make_shared<std::promise<T>>();
  gUi.RunAsync(CoreDispatcherPriority::Normal, [done, fn]() {
    try {
      done->set_value(fn());
    } catch (...) {
      done->set_exception(std::current_exception());
    }
  });
  return done->get_future().get();
}

void Say(std::wstring const& body) {
  OnUi<IAsyncOperation<winrt::Windows::UI::Popups::IUICommand>>([body]() {
    winrt::Windows::UI::Popups::MessageDialog dialog(hstring(body), kTitle);
    return dialog.ShowAsync();
  }).get();
}

// One add-on: bought as it is. Several: a list of big buttons, one each.
// -1 when the user backs out.
int Choose(std::vector<StoreProduct> const& products) {
  if (products.size() == 1) return 0;
  auto chosen = std::make_shared<int>(-1);
  OnUi<IAsyncOperation<controls::ContentDialogResult>>([&products, chosen]() {
    controls::ContentDialog dialog;
    dialog.Title(winrt::box_value(hstring(kTitle)));
    dialog.SecondaryButtonText(L"Cancel");
    controls::StackPanel list;
    controls::TextBlock intro;
    intro.Text(L"Thank you for considering it. Pick an amount:");
    intro.TextWrapping(xaml::TextWrapping::Wrap);
    intro.Margin(xaml::ThicknessHelper::FromLengths(0, 0, 0, 12));
    list.Children().Append(intro);
    for (size_t i = 0; i < products.size(); ++i) {
      controls::Button b;
      b.Content(winrt::box_value(products[i].Title() + L" \u2013 " +
                                 products[i].Price().FormattedPrice()));
      b.HorizontalAlignment(xaml::HorizontalAlignment::Stretch);
      b.MinHeight(48);
      b.Margin(xaml::ThicknessHelper::FromLengths(0, 0, 0, 8));
      const int index = static_cast<int>(i);
      b.Click([chosen, index, dialog](auto&&, auto&&) {
        *chosen = index;
        dialog.Hide();
      });
      list.Children().Append(b);
    }
    dialog.Content(list);
    return dialog.ShowAsync();
  }).get();
  return *chosen;
}

winrt::guid NewTrackingId() {
  GUID g{};
  ::CoCreateGuid(&g);
  return winrt::guid(g);
}

std::wstring Support() {
  if (!winrt::Windows::Foundation::Metadata::ApiInformation::IsTypePresent(
          L"Windows.Services.Store.StoreContext")) {
    Say(L"In-app purchases need Windows 10 Mobile version 1607 or later.");
    return L"unsupported";
  }
  StoreContext context =
      OnUi<StoreContext>([]() { return StoreContext::GetDefault(); });
  auto result = context
                    .GetAssociatedStoreProductsAsync(
                        {L"Durable", L"Consumable", L"UnmanagedConsumable"})
                    .get();
  std::vector<StoreProduct> products;
  if (!result.ExtendedError()) {
    for (auto const& kv : result.Products()) products.push_back(kv.Value());
  } else {
    Log::Write(L"store: add-ons not available, 0x" +
               std::to_wstring(static_cast<uint32_t>(result.ExtendedError())));
  }
  if (products.empty()) {
    Say(L"Supporting UniWeb with an in-app purchase will be possible once "
        L"it is installed from the Microsoft Store. Thank you!");
    return L"unavailable";
  }
  const int pick = Choose(products);
  if (pick < 0) return L"cancelled";
  StoreProduct product = products[pick];
  const hstring storeId = product.StoreId();
  auto purchase = OnUi<IAsyncOperation<
      winrt::Windows::Services::Store::StorePurchaseResult>>(
      [context, storeId]() { return context.RequestPurchaseAsync(storeId); })
                      .get();
  Log::Write(L"store: purchase of " + std::wstring(storeId) + L" ended " +
             std::to_wstring(static_cast<int>(purchase.Status())));
  switch (purchase.Status()) {
    case StorePurchaseStatus::Succeeded:
    case StorePurchaseStatus::AlreadyPurchased:
      break;
    case StorePurchaseStatus::NotPurchased:
      return L"cancelled";
    default:
      Say(L"The Microsoft Store could not complete the purchase. Please try "
          L"again later.");
      return L"failed";
  }
  // A consumable is reported used at once, so it can be bought again.
  try {
    const hstring kind = product.ProductKind();
    if (kind == L"Consumable" || kind == L"UnmanagedConsumable") {
      context.ReportConsumableFulfillmentAsync(storeId, 1, NewTrackingId()).get();
    }
  } catch (winrt::hresult_error const& e) {
    Log::Write(L"store: fulfilment not reported: " + std::wstring(e.message()));
  }
  Say(purchase.Status() == StorePurchaseStatus::AlreadyPurchased
          ? L"You already support UniWeb. Thank you!"
          : L"Thank you for supporting UniWeb!");
  return L"purchased";
}

}  // namespace

void InstallStoreBridge(CoreDispatcher const& ui) { gUi = ui; }

void OnStoreMessage(double id, std::wstring const& op, JsonObject const&,
                    void (*send)(JsonObject const&)) {
  JsonObject o;
  o.SetNamedValue(L"id", JsonValue::CreateNumberValue(id));
  o.SetNamedValue(L"op", JsonValue::CreateStringValue(op));
  bool ok = false;
  std::wstring status;
  if (op != L"store.support") {
    status = L"unknown op";
  } else if (!gUi) {
    status = L"no UI thread";
  } else if (gBusy.exchange(true)) {
    status = L"busy";  // a second tap while the first is still showing
  } else {
    try {
      status = Support();
      ok = status == L"purchased";
    } catch (winrt::hresult_error const& e) {
      status = L"error: " + std::wstring(e.message());
    } catch (...) {
      status = L"error";
    }
    gBusy = false;
  }
  Log::Write(L"store: " + op + L" -> " + status);
  o.SetNamedValue(L"ok", JsonValue::CreateBooleanValue(ok));
  o.SetNamedValue(L"status", JsonValue::CreateStringValue(status));
  send(o);
}

}  // namespace gecko_w10m::client

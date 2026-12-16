/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
#include "OCSPivotBridge.h"
#include "OCSPanelSession.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "Serialization/JsonSerializer.h"

FString UOCSPivotBridge::OpenPanel(int32 Seat, const FString& Platform)
{
    if (Dll || Seat != 0) return {};
    const FString Root = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir(), TEXT("../../.."));
    Dll = FPlatformProcess::GetDllHandle(*(Root /
        TEXT("prototypes/p07_ue5_interchange_pivot_click/_renders/cargo/release/ocs_ffi.dll")));
    if (!Dll) return {};
    Session = new OCSPanel::FSimulation();
    Session->Seat = uint8(Seat);
    if (!Session->Open(Dll, Root / TEXT("data/theaters/fulda_corridor_ci/TheaterManifest.toml"), Platform))
    {
        ClosePanel();
        return {};
    }
    return LexToString(Session->Entity);
}

bool UOCSPivotBridge::BindPivot(UStaticMeshComponent* Mesh, const FString& ControlId, int32 Stops)
{
    if (!Session || !IsValid(Mesh) || !Mesh->GetStaticMesh() || Targets.Contains(Mesh) ||
        ControlId.IsEmpty() || (Stops != 2 && Stops != 3)) return false;
    // P-02's three-position switches may be absent until their first Rust input.
    // Initialize only missing entries, then wait for a successful step and poll.
    const int32 Value = ReadSwitch(ControlId);
    if (Value == -1 && Stops == 3)
    {
        if (!Session->Send(ControlId, 1)) return false;
    }
    else if (Value < 0 || Value >= Stops) return false;
    Targets.Add(Mesh, FBinding{ControlId, Stops});
    Mesh->OnClicked.AddDynamic(this, &UOCSPivotBridge::HandleClick);
    return true;
}

int32 UOCSPivotBridge::ReadSwitch(const FString& ControlId) const
{
    int32 Value = -1;
    if (!Session) return -2;
    const auto Code = Session->ReadValue(ControlId, Value);
    if (Code == OcsResultCode::NotFound) return -1;
    return OCSPanel::Success(Code, TEXT("get_switch")) && Value >= 0 ? Value : -2;
}

int32 UOCSPivotBridge::ReadGearGauge() const
{
    OcsCockpitGaugesC G{};
    if (!Session || !OCSPanel::Success(Session->Gauges(Session->Sim, Session->Entity, &G), TEXT("gauges"))
        || G.entity_id != Session->Entity || !G.pilot_is_human) return -1;
    return G.gear_down;
}

FString UOCSPivotBridge::StepPanel()
{
    if (!Session || !Session->Advance()) return {};
    return FString::Printf(TEXT("%016llx"), Session->Hash);
}

void UOCSPivotBridge::HandleClick(UPrimitiveComponent* Component, FKey Button)
{
    const FBinding* Binding = Targets.Find(Component);
    if (!Session || !Binding || Button != EKeys::LeftMouseButton) return;
    ++Calls;
    const int32 Current = ReadSwitch(Binding->Key);
    if (Current < 0 || Current >= Binding->Stops) return;
    Request = (Current + 1) % Binding->Stops;
    if (Session->Send(Binding->Key, Request)) Sent = Binding->Key;
}

FString UOCSPivotBridge::ClickRay(FVector Start, FVector End)
{
    if (!Session || Targets.IsEmpty()) return {};
    UPrimitiveComponent* First = Targets.CreateConstIterator().Key().Get();
    UWorld* World = First ? First->GetWorld() : nullptr;
    if (!World) return {};
    Sent.Reset();
    Calls = 0;
    Request = -1;
    FHitResult Hit;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(OCSInterchangePick), true);
    Query.bReturnFaceIndex = true;
    const bool bHit = World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Query);
    const auto Result = MakeShared<FJsonObject>();
    if (bHit && Hit.GetComponent())
    {
        UPrimitiveComponent* Component = Hit.GetComponent();
        Result->SetStringField(TEXT("hit"), Component->GetPathName());
        Result->SetNumberField(TEXT("face"), Hit.FaceIndex);
        TArray<TSharedPtr<FJsonValue>> Point;
        for (int32 I = 0; I < 3; ++I) Point.Add(MakeShared<FJsonValueNumber>(Hit.ImpactPoint[I]));
        Result->SetArrayField(TEXT("impact_cm"), Point);
        if (Targets.Contains(Component)) Component->DispatchOnClicked(EKeys::LeftMouseButton);
    }
    Result->SetStringField(TEXT("sent"), Sent);
    Result->SetNumberField(TEXT("callbacks"), Calls);
    Result->SetNumberField(TEXT("requested"), Request);
    Result->SetNumberField(TEXT("tick_before"), Session->Tick);
    FString Json;
    FJsonSerializer::Serialize(Result, TJsonWriterFactory<>::Create(&Json));
    return Json;
}

void UOCSPivotBridge::ClosePanel()
{
    for (const auto& Pair : Targets)
        if (auto* Component = Pair.Key.Get())
            Component->OnClicked.RemoveDynamic(this, &UOCSPivotBridge::HandleClick);
    Targets.Reset();
    delete Session;
    Session = nullptr;
    if (Dll) FPlatformProcess::FreeDllHandle(Dll);
    Dll = nullptr;
}

void UOCSPivotBridge::BeginDestroy()
{
    ClosePanel();
    Super::BeginDestroy();
}

/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
#include "OCSSwitchCommandlet.h"
#include "Components/PointLightComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformProcess.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/ScopeExit.h"
#include "ProceduralMeshComponent.h"
#include "Serialization/JsonSerializer.h"
#include "ocs_ffi.h"

DEFINE_LOG_CATEGORY_STATIC(LogOCSSwitch, Log, All);

namespace
{
bool Success(OcsResultCode Result, const TCHAR* Name)
{
    if (Result == OcsResultCode::Ok) return true;
    UE_LOG(LogOCSSwitch, Error, TEXT("%s returned %d"), Name, int32(Result));
    return false;
}

struct FSimulation
{
    OcsUnifiedSimHandle* Sim = nullptr;
    uint64 Entity = 0, Hash = 0;
    int32 Tick = 0;
    uint8 Seat = 0;
    FString Control;

    decltype(&ocs_unified_sim_create_from_manifest_path) Create = nullptr;
    decltype(&ocs_unified_sim_destroy) Destroy = nullptr;
    decltype(&ocs_unified_sim_copy_flights) Flights = nullptr;
    decltype(&ocs_unified_sim_hot_swap_seat) Occupy = nullptr;
    decltype(&ocs_unified_sim_actuate_switch) Actuate = nullptr;
    decltype(&ocs_unified_sim_get_switch) Read = nullptr;
    decltype(&ocs_unified_sim_get_cockpit_gauges) Gauges = nullptr;
    decltype(&ocs_unified_sim_step) Step = nullptr;

    ~FSimulation() { if (Sim) Destroy(Sim); }

    bool Open(void* Dll, const FString& Path)
    {
        auto Bind = [Dll](auto& Fn, const TCHAR* Name)
        {
            Fn = reinterpret_cast<std::remove_reference_t<decltype(Fn)>>(FPlatformProcess::GetDllExport(Dll, Name));
            if (!Fn) UE_LOG(LogOCSSwitch, Error, TEXT("Missing export %s"), Name);
            return Fn != nullptr;
        };
        if (!Bind(Create, TEXT("ocs_unified_sim_create_from_manifest_path")) ||
            !Bind(Destroy, TEXT("ocs_unified_sim_destroy")) ||
            !Bind(Flights, TEXT("ocs_unified_sim_copy_flights")) ||
            !Bind(Occupy, TEXT("ocs_unified_sim_hot_swap_seat")) ||
            !Bind(Actuate, TEXT("ocs_unified_sim_actuate_switch")) ||
            !Bind(Read, TEXT("ocs_unified_sim_get_switch")) ||
            !Bind(Gauges, TEXT("ocs_unified_sim_get_cockpit_gauges")) ||
            !Bind(Step, TEXT("ocs_unified_sim_step"))) return false;
        FTCHARToUTF8 Utf8(*Path);
        if (!Success(Create(reinterpret_cast<const char*>(Utf8.Get()), Utf8.Length(), 0, 2026801, &Sim),
                     TEXT("create")) || !Sim) return false;
        OcsFlightSummaryC Rows[32]{};
        uintptr_t Count = 0;
        if (!Success(Flights(Sim, Rows, UE_ARRAY_COUNT(Rows), &Count), TEXT("flights")) ||
            Count > UE_ARRAY_COUNT(Rows)) return false;
        for (uintptr_t I = 0; I < Count; ++I)
        {
            if (Rows[I].alive && Rows[I].coalition == 1)
            {
                Entity = Rows[I].entity_id;
                break;
            }
        }
        return Entity && Success(Occupy(Sim, Entity, Seat, Seat, 1), TEXT("occupy")) && Advance();
    }

    bool Advance()
    {
        if (!Success(Step(Sim, &Hash), TEXT("step"))) return false;
        ++Tick; // One successful step_tick per C call. The ABI does not export a clock getter.
        return true;
    }

    bool Switch(int32& Value) const
    {
        FTCHARToUTF8 Id(*Control);
        return Success(Read(Sim, Entity, reinterpret_cast<const char*>(Id.Get()), Id.Length(), &Value),
                       TEXT("get_switch")) && (Value == 0 || Value == 1);
    }

    bool Queue(int32& Requested)
    {
        int32 Current = -1;
        if (!Switch(Current)) return false;
        Requested = 1 - Current;
        FTCHARToUTF8 Id(*Control);
        return Success(Actuate(Sim, Entity, Seat, reinterpret_cast<const char*>(Id.Get()), Id.Length(),
                               Requested), TEXT("actuate_switch"));
    }
};

FVector VectorFromJson(const TArray<TSharedPtr<FJsonValue>>& V)
{
    return FVector(V[0]->AsNumber(), V[1]->AsNumber(), V[2]->AsNumber());
}

struct FPanel
{
    UProceduralMeshComponent* Lever = nullptr;
    TArray<UPointLightComponent*> Lamps;
    FVector Grip;
    double Travel = 0.;

    bool Mount(AActor& Actor, const FJsonObject& Data, FSimulation& Session)
    {
        const auto& Spec = Data.GetObjectField(TEXT("control"));
        Session.Control = Spec->GetStringField(TEXT("ocs_control_id"));
        Session.Seat = uint8(Spec->GetIntegerField(TEXT("ocs_seat_id")));
        Travel = Spec->GetNumberField(TEXT("ocs_range_deg"));
        Grip = VectorFromJson(Data.GetArrayField(TEXT("grip")));
        USceneComponent* Root = NewObject<USceneComponent>(&Actor);
        Actor.SetRootComponent(Root);
        Root->RegisterComponent();

        for (const auto& Entry : Data.GetArrayField(TEXT("meshes")))
        {
            const auto& Mesh = Entry->AsObject();
            const FString Id = Mesh->GetStringField(TEXT("id"));
            const bool IsLever = Id == Session.Control;
            TArray<FVector> Vertices;
            TArray<int32> Indices;
            for (const auto& Point : Mesh->GetArrayField(TEXT("points")))
                Vertices.Add(VectorFromJson(Point->AsArray()));
            for (const auto& Index : Mesh->GetArrayField(TEXT("indices")))
                Indices.Add(int32(Index->AsNumber()));
            UProceduralMeshComponent* Part = NewObject<UProceduralMeshComponent>(&Actor, FName(*Id));
            Part->ComponentTags.Add(FName(*(TEXT("ocs_control_id=") + Id)));
            Part->SetupAttachment(Root);
            Part->SetRelativeLocation(VectorFromJson(Mesh->GetArrayField(TEXT("origin"))));
            Part->SetCollisionEnabled(IsLever ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
            Part->SetCollisionResponseToAllChannels(ECR_Block);
            Part->bUseAsyncCooking = false;
            Part->bUseComplexAsSimpleCollision = true;
            Part->CreateMeshSection(0, Vertices, Indices, {}, {}, {}, {}, IsLever);
            Part->RegisterComponent();
            if (IsLever)
            {
                Lever = Part;
                continue;
            }
            UPointLightComponent* Light = NewObject<UPointLightComponent>(&Actor);
            Light->SetupAttachment(Part);
            Light->SetRelativeLocation(FVector(-1.45, 0, 0));
            Light->SetLightColor(FLinearColor(0.05f, 1.f, 0.4f));
            Light->SetAttenuationRadius(1.8f);
            Light->SetCastShadows(false);
            Light->RegisterComponent();
            Lamps.Add(Light);
        }
        return Lever && Lamps.Num() == 3;
    }

    int32 LitMask() const
    {
        int32 Mask = 0;
        for (int32 I = 0; I < Lamps.Num(); ++I)
            if (Lamps[I]->IsVisible() && Lamps[I]->Intensity > 0.f) Mask |= 1 << I;
        return Mask;
    }

    // The only visual writes. Switch and gear gauge come from distinct Rust calls.
    bool Refresh(const FSimulation& Session, int32& Value, int32& Gear)
    {
        OcsCockpitGaugesC G{};
        if (!Session.Switch(Value) ||
            !Success(Session.Gauges(Session.Sim, Session.Entity, &G), TEXT("gauges")) ||
            G.entity_id != Session.Entity || !G.pilot_is_human || G.gear_down > 1) return false;
        Gear = G.gear_down;
        // P-02 is authored at the down stop. glTF X maps to UE Y, with reversed pitch.
        Lever->SetRelativeRotation(FRotator(Value ? 0. : -Travel, 0., 0.));
        for (UPointLightComponent* Lamp : Lamps)
        {
            Lamp->SetIntensity(Gear ? 1.f : 0.f);
            Lamp->SetVisibility(Gear != 0);
        }
        return true;
    }

    bool Pick(UWorld& World, bool Miss, FHitResult& Hit)
    {
        const FVector Target = Lever->GetComponentTransform().TransformPosition(Grip);
        const FVector Start(-45., 0., 0.);
        const FVector Aim = Target + FVector(0., Miss ? 12. : 0., 0.);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(OCSSwitchPick), true);
        Query.bReturnFaceIndex = true;
        if (!World.LineTraceSingleByChannel(Hit, Start, Start + (Aim - Start) * 1.4, ECC_Visibility, Query))
            return Miss;
        if (Miss || Hit.GetComponent() != Lever || Hit.FaceIndex == INDEX_NONE) return false;
        Hit.GetComponent()->DispatchOnClicked(EKeys::LeftMouseButton);
        return true;
    }
};
}

UOCSSwitchCommandlet::UOCSSwitchCommandlet()
{
    IsClient = IsServer = false;
    IsEditor = LogToConsole = true;
}

void UOCSSwitchCommandlet::HandleClick(UPrimitiveComponent* Component, FKey Button)
{
    if (Button == EKeys::LeftMouseButton && Submit) Submit(Component);
}

int32 UOCSSwitchCommandlet::Main(const FString& Params)
{
    const FString Root = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir(), TEXT("../../.."));
    const FString Scratch = Root / TEXT("prototypes/p05_ue5_switch_roundtrip/_renders");
    FString Source;
    TSharedPtr<FJsonObject> Data;
    if (!FFileHelper::LoadFileToString(Source, *(Scratch / TEXT("panel.json"))) ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Source), Data) || !Data) return 1;

    void* Dll = FPlatformProcess::GetDllHandle(*(Scratch / TEXT("cargo/release/ocs_ffi.dll")));
    if (!Dll) return 2;
    ON_SCOPE_EXIT { FPlatformProcess::FreeDllHandle(Dll); };
    UWorld* World = UWorld::CreateWorld(EWorldType::Game, false);
    if (!World) return 3;
    ON_SCOPE_EXIT { World->DestroyWorld(false); };
    AActor* Actor = World->SpawnActor<AActor>();
    FSimulation Session;
    FPanel Panel;
    if (!Actor || !Panel.Mount(*Actor, *Data, Session)) return 4;
    if (!Session.Open(Dll, Root / TEXT("data/theaters/fulda_corridor_ci/TheaterManifest.toml"))) return 5;

    int32 Calls = 0, Requested = -1;
    bool Queued = false;
    Submit = [&](UPrimitiveComponent* Component)
    {
        ++Calls;
        if (Component == Panel.Lever && Component->ComponentHasTag(FName(*(TEXT("ocs_control_id=") + Session.Control))))
            Queued = Session.Queue(Requested);
    };
    Panel.Lever->OnClicked.AddDynamic(this, &UOCSSwitchCommandlet::HandleClick);
    ON_SCOPE_EXIT {
        Panel.Lever->OnClicked.RemoveDynamic(this, &UOCSSwitchCommandlet::HandleClick);
        Submit = nullptr;
    };

    FString Csv(TEXT("trial,entity,seat,control,tick,hash,request,calls,face,impact_x,impact_y,impact_z,pre_switch,pre_gear,pre_pitch,pre_mask,raw_pitch,raw_mask,queued_switch,queued_gear,queued_pitch,queued_mask,post_switch,post_gear,post_pitch,post_mask,pick_us,total_us\n"));
    auto Pitch = [&]() { return Panel.Lever->GetRelativeRotation().Pitch; };
    for (int32 Trial = 0; Trial <= 12; ++Trial)
    {
        const bool Miss = Trial == 0;
        Calls = 0;
        Requested = -1;
        Queued = false;
        int32 Before, GearBefore, Pending, GearPending, After, GearAfter;
        if (!Panel.Refresh(Session, Before, GearBefore)) return 6;
        const double PrePitch = Pitch();
        const int32 PreMask = Panel.LitMask();
        FHitResult Hit;
        const double Start = FPlatformTime::Seconds();
        if (!Panel.Pick(*World, Miss, Hit) || Calls != int32(!Miss) || Queued != !Miss) return 7;
        const double PickUs = (FPlatformTime::Seconds() - Start) * 1.e6;
        // Observe the components before polling again, so a local speculative throw cannot hide.
        const double RawPitch = Pitch();
        const int32 RawMask = Panel.LitMask();
        if (!Panel.Refresh(Session, Pending, GearPending)) return 8;
        const double QueuedPitch = Pitch();
        const int32 QueuedMask = Panel.LitMask();
        if (!Session.Advance() || !Panel.Refresh(Session, After, GearAfter)) return 9;
        const double PostPitch = Pitch();
        const int32 PostMask = Panel.LitMask();
        const double TotalUs = (FPlatformTime::Seconds() - Start) * 1.e6;
        Csv.Appendf(TEXT("%d,%llu,%d,%s,%d,%016llx,%d,%d,%d,%.7f,%.7f,%.7f,"),
                    Trial, Session.Entity, int32(Session.Seat), *Session.Control, Session.Tick,
                    Session.Hash, Requested, Calls, Hit.FaceIndex, Hit.ImpactPoint.X, Hit.ImpactPoint.Y, Hit.ImpactPoint.Z);
        Csv.Appendf(TEXT("%d,%d,%.6f,%d,%.6f,%d,%d,%d,%.6f,%d,%d,%d,%.6f,%d,%.3f,%.3f\n"),
                    Before, GearBefore, PrePitch, PreMask, RawPitch, RawMask, Pending, GearPending,
                    QueuedPitch, QueuedMask, After, GearAfter, PostPitch, PostMask, PickUs, TotalUs);
    }
    if (!FFileHelper::SaveStringToFile(Csv, *(Scratch / TEXT("native.csv")),
                                      FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)) return 10;
    UE_LOG(LogOCSSwitch, Display, TEXT("P05_SWITCH_TRACE_WRITTEN"));
    return 0;
}

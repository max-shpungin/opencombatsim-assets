/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/

#include "OCSMotionCommandlet.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformProcess.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/ScopeExit.h"
#include "Modules/ModuleManager.h"
#include "ocs_ffi.h"

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, OCSMotion, "OCSMotion");
DEFINE_LOG_CATEGORY_STATIC(LogOCSMotion, Log, All);

namespace
{
static_assert(sizeof(FVector) == 24 && sizeof(FQuat) == 32);
static_assert(sizeof(OcsTransform64) == 56 && sizeof(OcsEntityInterpolatedPose64) == 136);

constexpr int32 TickCount = 360;
constexpr uint64 Entity = 1125904201809921ULL;
constexpr uint64 Seed = 419;
constexpr uint8 Preset = 3;
const FVector OriginCm(500000000., -320000000., 120000000.);
const FVector EyeCm(83.125, -4.625, 114.75);

struct FTickPose
{
    uint64 Hash = 0;
    OcsEntityInterpolatedPose64 Pose{};
};

bool CheckResult(OcsResultCode Code, const TCHAR* Call)
{
    if (Code == OcsResultCode::Ok) return true;
    UE_LOG(LogOCSMotion, Error, TEXT("%s returned %d"), Call, int32(Code));
    return false;
}

// Import declarations from the generated header, without a static link or DLL search on PATH.
struct FBridge
{
    decltype(&ocs_unified_sim_create_from_manifest_path) Create = nullptr;
    decltype(&ocs_unified_sim_step) Step = nullptr;
    decltype(&ocs_unified_sim_copy_poses) Copy = nullptr;
    decltype(&ocs_unified_sim_destroy) Destroy = nullptr;
    decltype(&ocs_sim_interpolate_pose) Interpolate = nullptr;

    bool Bind(void* Library)
    {
        Create = reinterpret_cast<decltype(Create)>(FPlatformProcess::GetDllExport(Library, TEXT("ocs_unified_sim_create_from_manifest_path")));
        Step = reinterpret_cast<decltype(Step)>(FPlatformProcess::GetDllExport(Library, TEXT("ocs_unified_sim_step")));
        Copy = reinterpret_cast<decltype(Copy)>(FPlatformProcess::GetDllExport(Library, TEXT("ocs_unified_sim_copy_poses")));
        Destroy = reinterpret_cast<decltype(Destroy)>(FPlatformProcess::GetDllExport(Library, TEXT("ocs_unified_sim_destroy")));
        Interpolate = reinterpret_cast<decltype(Interpolate)>(FPlatformProcess::GetDllExport(Library, TEXT("ocs_sim_interpolate_pose")));
        return Create && Step && Copy && Destroy && Interpolate;
    }
};

struct FSession
{
    const FBridge& Api;
    OcsUnifiedSimHandle* Handle = nullptr;

    explicit FSession(const FBridge& InApi) : Api(InApi) {}
    ~FSession() { if (Handle) Api.Destroy(Handle); }

    bool Open(const FString& Path)
    {
        FTCHARToUTF8 Utf8(*Path);
        return CheckResult(Api.Create(reinterpret_cast<const char*>(Utf8.Get()), Utf8.Length(),
                                      Preset, Seed, &Handle), TEXT("create")) && Handle;
    }

    bool Next(FTickPose& Sample)
    {
        OcsEntityInterpolatedPose64 Buffer[32];
        uintptr_t Written = 0;
        if (!CheckResult(Api.Step(Handle, &Sample.Hash), TEXT("step")) ||
            !CheckResult(Api.Copy(Handle, Buffer, UE_ARRAY_COUNT(Buffer), &Written), TEXT("copy")) ||
            Written > UE_ARRAY_COUNT(Buffer)) return false;
        for (uintptr_t I = 0; I < Written; ++I)
        {
            if (Buffer[I].entity_id == Entity)
            {
                Sample.Pose = Buffer[I];
                return true;
            }
        }
        return false;
    }
};

void AppendPose(FString& Out, const OcsTransform64& Pose)
{
    for (double Value : Pose.offset_ned_m) Out.Appendf(TEXT(",%.17g"), Value);
    for (double Value : Pose.quat_xyzw) Out.Appendf(TEXT(",%.17g"), Value);
}

void AppendTransform(FString& Out, const FTransform& Transform)
{
    const FVector P = Transform.GetLocation();
    const FQuat Q = Transform.GetRotation();
    AppendPose(Out, {{P.X, P.Y, P.Z}, {Q.X, Q.Y, Q.Z, Q.W}});
}

bool RecordTape(const FBridge& Api, const FString& Manifest, const FString& Path)
{
    FSession Session(Api);
    if (!Session.Open(Manifest)) return false;
    FString Out(TEXT("tick,sim_hash,entity,prev_n,prev_e,prev_d,prev_x,prev_y,prev_z,prev_w,curr_n,curr_e,curr_d,curr_x,curr_y,curr_z,curr_w\n"));
    for (int32 I = 1; I <= TickCount; ++I)
    {
        FTickPose Sample;
        if (!Session.Next(Sample)) return false;
        Out.Appendf(TEXT("%d,%016llx,%llu"), I, Sample.Hash, Sample.Pose.entity_id);
        AppendPose(Out, Sample.Pose.prev);
        AppendPose(Out, Sample.Pose.curr);
        Out += TEXT("\n");
    }
    return FFileHelper::SaveStringToFile(Out, *Path, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

bool ReadTape(const FString& Path, TArray<FTickPose>& Tape)
{
    TArray<FString> Lines;
    if (!FFileHelper::LoadFileToStringArray(Lines, *Path) || Lines.Num() != TickCount + 1) return false;
    for (int32 I = 1; I <= TickCount; ++I)
    {
        TArray<FString> Fields;
        Lines[I].ParseIntoArray(Fields, TEXT(","), false);
        if (Fields.Num() != 17 || FCString::Atoi(*Fields[0]) != I) return false;
        FTickPose& Sample = Tape.AddDefaulted_GetRef();
        Sample.Hash = FCString::Strtoui64(*Fields[1], nullptr, 16);
        Sample.Pose.entity_id = FCString::Strtoui64(*Fields[2], nullptr, 10);
        if (Sample.Pose.entity_id != Entity) return false;
        int32 Index = 3;
        for (OcsTransform64* Pose : {&Sample.Pose.prev, &Sample.Pose.curr})
        {
            for (double& V : Pose->offset_ned_m) V = FCString::Atod(*Fields[Index++]);
            for (double& V : Pose->quat_xyzw) V = FCString::Atod(*Fields[Index++]);
        }
    }
    return true;
}

bool RunSeries(const FBridge& Api, const FString& Manifest, const TArray<FTickPose>& Tape,
               AActor& Body, UCameraComponent& Eye, bool Live, int32 Hz, const FString& Scratch)
{
    FSession Session(Api);
    if (Live && !Session.Open(Manifest)) return false;

    FString Out;
    Out.Reserve(512 * 1024);
    int32 Last = -1;
    FTickPose Sample;
    // Include the right endpoint once. All other frame phases use integer clock arithmetic.
    for (int32 Frame = 0; Frame <= TickCount * Hz / 60; ++Frame)
    {
        const int32 Index = FMath::Min(Frame * 60 / Hz, TickCount - 1);
        const double Alpha = double(Frame * 60 - Index * Hz) / Hz;
        const double Start = FPlatformTime::Seconds();
        if (Index != Last)
        {
            if (Index != Last + 1) return false;
            if (Live)
            {
                if (!Session.Next(Sample)) return false;
            }
            else
            {
                Sample = Tape[Index];
                // Same orientation, opposite representative. Exercise the shortest arc.
                if (Index % 2) for (double& V : Sample.Pose.curr.quat_xyzw) V = -V;
            }
        }
        const OcsTransform64 Pose = Api.Interpolate(Sample.Pose, Alpha);
        const double* P = Pose.offset_ned_m;
        const double* Q = Pose.quat_xyzw;
        // Reflect both body and world Z. The quaternion vector is axial, hence (-x,-y,z).
        const FVector Location = OriginCm + FVector(P[0], P[1], -P[2]) * 100.;
        const FQuat Attitude(-Q[0], -Q[1], Q[2], Q[3]);
        if (Location.ContainsNaN() || Attitude.ContainsNaN() || !Attitude.IsNormalized() ||
            !Body.SetActorLocationAndRotation(Location, Attitude, false, nullptr, ETeleportType::TeleportPhysics))
            return false;
        const FTransform ActorPose = Body.GetActorTransform();
        const FTransform CameraPose = Eye.GetComponentTransform();
        const double CostUs = (FPlatformTime::Seconds() - Start) * 1.e6;

        // Exclude file formatting and deterministic replay comparisons from CPU timings.
        if (Live && Index != Last)
        {
            const FTickPose& Expected = Tape[Index];
            if (Sample.Hash != Expected.Hash ||
                FMemory::Memcmp(&Sample.Pose.prev, &Expected.Pose.prev, sizeof(OcsTransform64)) ||
                FMemory::Memcmp(&Sample.Pose.curr, &Expected.Pose.curr, sizeof(OcsTransform64)))
            {
                UE_LOG(LogOCSMotion, Error, TEXT("Hash or pose mismatch at tick %d"), Index + 1);
                return false;
            }
        }
        Last = Index;
        Out.Appendf(TEXT("%d,%d,%.17g,%.6f,%016llx"), Frame, Index + 1, Alpha, CostUs, Sample.Hash);
        AppendPose(Out, Pose);
        AppendTransform(Out, ActorPose);
        AppendTransform(Out, CameraPose);
        Out += TEXT("\n");
    }
    const FString Name = FString::Printf(TEXT("%s_%d.csv"), Live ? TEXT("live") : TEXT("recorded"), Hz);
    UE_LOG(LogOCSMotion, Display, TEXT("Verified %s through tick %d"), *Name, Last + 1);
    return Last + 1 == TickCount &&
           FFileHelper::SaveStringToFile(Out, *(Scratch / Name), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}
}

UOCSMotionCommandlet::UOCSMotionCommandlet()
{
    IsClient = IsServer = false;
    IsEditor = LogToConsole = true;
}

int32 UOCSMotionCommandlet::Main(const FString& Params)
{
    const FString Root = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir(), TEXT("../../.."));
    const FString Task = Root / TEXT("prototypes/p04_ue5_ffi_lwc_motion");
    const FString Scratch = Task / TEXT("_renders");
    const FString Manifest = Root / TEXT("data/theaters/fulda_corridor_ci/TheaterManifest.toml");
    const FString Path = Task / TEXT("pose_tape.csv");
    void* Library = FPlatformProcess::GetDllHandle(*(Scratch / TEXT("cargo/release/ocs_ffi.dll")));
    if (!Library) return 1;
    ON_SCOPE_EXIT { FPlatformProcess::FreeDllHandle(Library); };
    FBridge Api;
    if (!Api.Bind(Library)) return 2;
    if (FParse::Param(*Params, TEXT("RecordTape")) && !RecordTape(Api, Manifest, Path)) return 3;
    TArray<FTickPose> Tape;
    if (!ReadTape(Path, Tape)) return 4;

    UWorld* World = UWorld::CreateWorld(EWorldType::Game, false);
    if (!World) return 5;
    ON_SCOPE_EXIT { World->DestroyWorld(false); };
    AActor* Body = World->SpawnActor<AActor>();
    if (!Body) return 6;
    USceneComponent* Pivot = NewObject<USceneComponent>(Body);
    Body->SetRootComponent(Pivot);
    Pivot->RegisterComponent();
    UCameraComponent* Eye = NewObject<UCameraComponent>(Body);
    Eye->SetupAttachment(Pivot);
    Eye->SetRelativeLocation(EyeCm);
    Eye->RegisterComponent();

    for (bool Live : {false, true})
    {
        for (int32 Hz : {90, 120})
        {
            if (!RunSeries(Api, Manifest, Tape, *Body, *Eye, Live, Hz, Scratch)) return 7;
        }
    }
    UE_LOG(LogOCSMotion, Display, TEXT("P04_MOTION_OK"));
    return 0;
}

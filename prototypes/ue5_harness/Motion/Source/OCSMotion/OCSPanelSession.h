/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
#pragma once

#include "CoreMinimal.h"
#include "HAL/PlatformProcess.h"
#include "ocs_ffi.h"

namespace OCSPanel
{
inline bool Success(OcsResultCode Result, const TCHAR* Name)
{
    if (Result == OcsResultCode::Ok) return true;
    UE_LOG(LogTemp, Error, TEXT("%s returned %d"), Name, int32(Result));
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

    bool Open(void* Dll, const FString& Path, const FString& Platform = FString())
    {
        auto Bind = [Dll](auto& Fn, const TCHAR* Name)
        {
            Fn = reinterpret_cast<std::remove_reference_t<decltype(Fn)>>(FPlatformProcess::GetDllExport(Dll, Name));
            if (!Fn) UE_LOG(LogTemp, Error, TEXT("Missing export %s"), Name);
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
            const char* Id = reinterpret_cast<const char*>(Rows[I].platform_id_utf8);
            if (Rows[I].alive && Rows[I].coalition == 1 &&
                (Platform.IsEmpty() || Platform.Equals(UTF8_TO_TCHAR(Id), ESearchCase::CaseSensitive)))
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

    OcsResultCode ReadValue(const FString& Key, int32& Value) const
    {
        FTCHARToUTF8 Id(*Key);
        return Read(Sim, Entity, reinterpret_cast<const char*>(Id.Get()), Id.Length(), &Value);
    }

    bool Switch(int32& Value) const
    {
        return Success(ReadValue(Control, Value), TEXT("get_switch")) && (Value == 0 || Value == 1);
    }

    bool Queue(int32& Requested)
    {
        int32 Current = -1;
        if (!Switch(Current)) return false;
        Requested = 1 - Current;
        return Send(Control, Requested);
    }

    bool Send(const FString& Key, int32 Requested)
    {
        FTCHARToUTF8 Id(*Key);
        return Success(Actuate(Sim, Entity, Seat, reinterpret_cast<const char*>(Id.Get()), Id.Length(),
                               Requested), TEXT("actuate_switch"));
    }
};
}

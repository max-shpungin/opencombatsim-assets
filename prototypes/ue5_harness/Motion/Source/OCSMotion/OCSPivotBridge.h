/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
#pragma once

#include "CoreMinimal.h"
#include "InputCoreTypes.h"
#include "OCSPivotBridge.generated.h"

class UStaticMeshComponent;
namespace OCSPanel { struct FSimulation; }

// The editor test supplies camera rays. Only OnClicked can submit a picked input.
UCLASS(BlueprintType)
class UOCSPivotBridge : public UObject
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="OCS")
    FString OpenPanel(int32 Seat, const FString& Platform);

    UFUNCTION(BlueprintCallable, Category="OCS")
    bool BindPivot(UStaticMeshComponent* Mesh, const FString& ControlId, int32 Stops);

    UFUNCTION(BlueprintCallable, Category="OCS")
    int32 ReadSwitch(const FString& ControlId) const;

    UFUNCTION(BlueprintCallable, Category="OCS")
    int32 ReadGearGauge() const;

    UFUNCTION(BlueprintCallable, Category="OCS")
    FString StepPanel();

    UFUNCTION(BlueprintCallable, Category="OCS")
    FString ClickRay(FVector Start, FVector End);

    UFUNCTION(BlueprintCallable, Category="OCS")
    void ClosePanel();

    virtual void BeginDestroy() override;

private:
    UFUNCTION()
    void HandleClick(UPrimitiveComponent* Component, FKey Button);

    struct FBinding
    {
        FString Key;
        int32 Stops;
    };
    TMap<TWeakObjectPtr<UPrimitiveComponent>, FBinding> Targets;
    OCSPanel::FSimulation* Session = nullptr;
    void* Dll = nullptr;
    int32 Calls = 0;
    int32 Request = -1;
    FString Sent;
};

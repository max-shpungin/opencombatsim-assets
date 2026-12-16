/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
#pragma once

#include "Commandlets/Commandlet.h"
#include "InputCoreTypes.h"
#include "OCSSwitchCommandlet.generated.h"

class UPrimitiveComponent;

UCLASS()
class UOCSSwitchCommandlet : public UCommandlet
{
    GENERATED_BODY()

public:
    UOCSSwitchCommandlet();
    virtual int32 Main(const FString& Params) override;

private:
    UFUNCTION()
    void HandleClick(UPrimitiveComponent* Component, FKey Button);

    TFunction<void(UPrimitiveComponent*)> Submit;
};

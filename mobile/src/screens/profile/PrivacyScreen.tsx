import React, { useState } from 'react';
import { NativeStackScreenProps } from '@react-navigation/native-stack';
import {
  AppButton,
  AppText,
  Checkbox,
  ChoiceChips,
  FormScreen,
} from '../../components';
import { useSubmit } from '../../hooks/useSubmit';
import { ProfileStackParamList } from '../../navigation/types';
import { Audience, profileService } from '../../services/api';
import { useProfile } from '../../store/ProfileContext';
import { colors } from '../../theme';
import {
  CONTACT_AUDIENCES,
  INCOME_AUDIENCES,
  PHOTO_AUDIENCES,
} from './options';
import { formErrorOf } from './StepLayout';

export function PrivacyScreen({
  navigation,
}: NativeStackScreenProps<ProfileStackParamList, 'Privacy'>) {
  const { profile, setPrivacy } = useProfile();
  const { submit, isSubmitting, errors } = useSubmit();
  const current = profile.privacy;
  const [photos, setPhotos] = useState<Audience>(current.photo_visibility);
  const [contact, setContact] = useState<Audience>(current.contact_visibility);
  const [income, setIncome] = useState<Audience>(current.income_visibility);
  const [hidden, setHidden] = useState(current.hide_profile);
  const [online, setOnline] = useState(current.show_online_status);

  const save = () =>
    submit(async () => {
      setPrivacy(
        await profileService.updatePrivacy({
          photo_visibility: photos,
          contact_visibility: contact,
          income_visibility: income,
          hide_profile: hidden,
          show_online_status: online,
        }),
      );
      navigation.goBack();
    });

  return (
    <FormScreen title="Privacy" error={formErrorOf(errors)} belowHeader>
      <AppText color={colors.textSecondary}>
        Connections are members whose interest you have accepted. Contact
        details are never shown to all members.
      </AppText>
      <ChoiceChips
        label="Who can see my photos"
        options={PHOTO_AUDIENCES}
        value={photos}
        onChange={setPhotos}
      />
      <ChoiceChips
        label="Who can see my contact details"
        options={CONTACT_AUDIENCES}
        value={contact}
        onChange={setContact}
      />
      <ChoiceChips
        label="Who can see my income"
        options={INCOME_AUDIENCES}
        value={income}
        onChange={setIncome}
      />
      <Checkbox
        label="Hide my profile. Nobody can find or view it until I show it again."
        checked={hidden}
        onChange={setHidden}
      />
      <Checkbox
        label="Show connections when I am online or was last seen in chat."
        checked={online}
        onChange={setOnline}
      />
      <AppButton label="Save" loading={isSubmitting} onPress={save} />
    </FormScreen>
  );
}
